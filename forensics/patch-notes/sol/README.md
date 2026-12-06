# Patch Notes Writeup

## Overview

We get a ransomware binary (`encryptor.exe`), the database it encrypted (`database.db.enc`), and five minutes of Wireshark capture taken on the victim. The description links the DEF CON SG 2026 challenge this follows, whose encryptor leaked its random nonce to the C2, and says the new version stops that and no longer trusts the victim's clock. So the first job is to find out where the new build's key comes from.

## Reversing the encryptor

It's a stripped Go binary, but Go keeps function names in its `pclntab`, so Ghidra with the [GolangAnalyzerExtension](https://github.com/mooncat-greenpy/Ghidra_GolangAnalyzerExtension) (or GoReSym/IDA) recovers them. `main.main` calls `encryptor.Run`, which:

1. Reads the hostname and the lowest-sorted MAC address (lowercase, colon-separated), as the DEF CON version did, and builds a victim ID from their MD5.
2. Calls `encryptor/internal/checkin.Await`. This POSTs `{"id": ..., "host": <hostname>, "build": "2.0.3"}` to `http://q7m2vx0kf9ta.top:8080/checkin` up to 10 times with a 5 s sleep. A 410 exits (kill switch), anything other than 200 retries, and a 200 returns `http.ParseTime(resp.Header.Get("Date"))`.
3. Passes the hostname, the MAC and that time to `cryptoutil.KeyAndNonce`. It hashes `hostname|mac|unix_seconds` (the seconds via `strconv.FormatInt(t.Unix(), 10)`) with SHA-256 to get the key, and takes the first 16 bytes of SHA-256 of the key as the nonce.
4. Encrypts `C:\ProgramData\TopSecret\database.db` with AES-CTR and deletes the original.

So the key is the DEF CON key material plus the C2's clock at the moment it said yes. The nonce no longer goes anywhere, but all three inputs are in the capture.

## Finding the inputs in the capture

The capture is mostly the user browsing (TLS and QUIC) and Windows talking to Microsoft. The C2 domain from the binary finds the right traffic: `dns.qry.name == "q7m2vx0kf9ta.top"` resolves it to `203.0.113.47`, then:

```sh
tshark -r capture.pcapng -Y 'ip.addr == 203.0.113.47 && http' \
  -T fields -e frame.number -e frame.time -e eth.src -e http.file_data -e http.response.code -e http.date
```

(`http.file_data` prints as hex in recent tshark; Follow TCP Stream in Wireshark shows it as text.)

- **Hostname:** each check-in's body is `{"id":"ae22e40ed10c1f96961068b74d49aa70","host":"EDGE-DB-002","build":"2.0.3"}`.
- **MAC:** the check-ins' Ethernet source, `bc:24:11:11:5e:36`. It's the victim's only network adapter, so it's also the lowest-sorted MAC.
- **Time:** there are two check-ins. The first gets `503 Service Unavailable`, and the binary retries 5 s later (with a fresh DNS lookup) and gets `200 OK` with `Date: Tue, 01 Dec 2026 19:20:15 GMT`.

Things that look right but aren't:

- The packet times. The capture was taken on the victim, whose clock is about 3m43s behind the C2 (the 200 arrives at 19:16:31 UTC by the victim's clock). The binary never reads the local clock.
- The 503's `Date` (19:20:10). The binary only parses the header once the status is 200.
- Any other `Date` header. The user's visits to neverssl.com and some Edge and Bing requests are plain HTTP too, so `http.date` alone returns a dozen more.
- The victim ID. It's an MD5 of the hostname and MAC, not the key.

## Decrypting

`19:20:15 GMT` on 1 Dec 2026 is Unix time `1796152815`, so the key is `SHA256("EDGE-DB-002|bc:24:11:11:5e:36|1796152815")`, the nonce is the first 16 bytes of its SHA-256, and AES-CTR decryption gives a SQLite database whose only table holds the flag.

## Flag

```text
CYBLTZ2026{t1ck1ng_c2_b0mb}
```

## Solve Script

[`solve.py`](solve.py) does the conversion, derives the key and nonce, checks for the `SQLite format 3` header, and reads the flag from the database's only table:

```sh
uv run solve.py database.db.enc EDGE-DB-002 bc:24:11:11:5e:36 "Tue, 01 Dec 2026 19:20:15 GMT"
```
