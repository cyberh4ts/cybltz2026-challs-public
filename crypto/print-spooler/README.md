# Print Spooler

A capture-only crypto challenge based on CVE-2022-26320, the weak RSA key generation that Hanno Böck found in Fujifilm (Fuji Xerox) and Canon printers in 2022. The printer's self-signed TLS certificate holds an RSA key whose two primes are a few hundred apart, so Fermat's factorization method recovers the private key from the public key instantly. The captured print session uses RSA key exchange (`TLS_RSA_WITH_AES_256_GCM_SHA384`, no forward secrecy), so that key decrypts the whole session, and the flag is in the printed PDF.

The "vulnerability" the sysadmin mentions is real: Fujifilm's fixed firmware stops _new_ weak keys, and customers also had to regenerate the self-signed certificate after upgrading. This printer is still using its 2021 key.

## Challenge Description

- Category: Crypto
- Difficulty: Easy
- Author: @commit2main
- Files: `distrib/capture.pcap` (one mDNS printer announcement and one IPP-over-TLS (IPPS) print session on port 631)

> our local sysadmin said something about the printer needing a firmware update or something cuz of some "vulnerability"
>
> whatever that means bro im printing whatever i want on the printer either ways

## How It Works

`generate.py` makes the key the way the vulnerable Rambus SafeZone module did (a random prime `p`, then `q` = the next prime after `p`), wraps it in a self-signed certificate dated 2021, and runs a real TLS 1.2 handshake in memory with Python's `ssl` module. The printer side only offers `AES256-GCM-SHA384` (RSA key exchange) and has session tickets and the extended master secret turned off, like an older embedded TLS stack. The client offers OpenSSL's normal list, so the printer is what forces RSA key exchange. The raw TLS bytes are then wrapped in TCP/IP packets with Scapy.

## Intended Solve

1. Open the capture. The mDNS announcement and the certificate in the TLS handshake both name the printer: a FUJI XEROX DocuPrint C3555 d.
2. Searching the model leads to Fujifilm's March 2022 advisory and CVE-2022-26320 (Fermat factoring). Running a key checker such as `badkeys` on the certificate flags it too.
3. Factor the modulus with Fermat's method (or `badkeys --keyrecover`) and rebuild the private key.
4. Load the key into Wireshark (Preferences → RSA Keys). The session decrypts to an `IPP Request (Print-Job)`. Export it (File → Export Objects → HTTP), cut everything before `%PDF`, and open the memo.

`sol/solve.py` does it all in Python without Wireshark.

Full writeup: [sol/README.md](sol/README.md).

## Design Notes

- **Real bug, real advice.** The key generation, the affected model (DocuPrint C3555 d, fixed in firmware 1.57.6), and "regenerate the certificate after upgrading" all come from [Fujifilm's advisory](https://www.fujifilm.com/fb/en/news/215e) and [Böck's write-up](https://fermatattack.secvuln.info/).
- **Why the session is decryptable.** The printer only supports RSA key exchange, so the client encrypts the premaster secret straight to the printer's key. With ECDHE the recovered key would only prove identity and decrypt nothing. Old printer TLS stacks commonly lacked ECDHE.
- **Prior art.** Square CTF 2022 "Hard Copy" has the same overall shape (printer, close primes, TLS_RSA, IPP print job). This one differs in that no source is given: players find the weakness from the device itself, through the model name and the vendor advisory. Weak-certificate-in-a-pcap challenges are otherwise a familiar pattern, which suits easy.
- **No shortcuts.** The flag only exists inside the encrypted print job, there's no TLS key log in the capture, and the key is fresh per build, so it isn't in factordb.

## Layout

- `src/generate.py`: builds `distrib/capture.pcap`
- `src/requirements.txt`: pinned cryptography and Scapy
- `sol/solve.py`: reference solver; reads only `distrib/` and prints the flag
- `sol/README.md`: solution writeup
- `sol/evidence/`: the decrypted memo (PDF) and a screenshot of it, used in the writeup
- `distrib/capture.pcap`: player evidence

## Deployment

No live service is needed; nothing to deploy. To rebuild the capture, follow the commands in [Flag Configuration](#flag-configuration). To check the capture before the event:

```sh
python sol/solve.py
```

It prints the certificate subject, the prime gap, the decrypted request line, and the flag. The Wireshark path was also checked with `tshark` 4.7.4 and `badkeys`:

```sh
tshark -r distrib/capture.pcap -Y 'tls.handshake.type==11' \
  -T fields -e tls.handshake.certificate | xxd -r -p > cert.der
openssl x509 -inform der -in cert.der -out cert.pem
badkeys --keyrecover cert.pem          # "fermat vulnerability" + the private key
tshark -r distrib/capture.pcap -o 'uat:rsa_keys:"/path/to/key.pem",""'   # shows IPP
```

## Flag Configuration

The flag is printed on the memo. To change it, regenerate the capture, and update `challenge.yml` and the flag in `sol/README.md` (the Flag section and the screenshot's alt text) to match:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r src/requirements.txt
CHALLENGE_FLAG='CYBLTZ2026{pr1nt3r_spYw4re}' python src/generate.py
python sol/solve.py --pdf sol/evidence/memo.pdf
pdftoppm -png -r 110 -singlefile -y 40 -W 820 -H 240 sol/evidence/memo.pdf sol/evidence/memo
```

The last two lines refresh the writeup's copy of the memo and its screenshot. The default flag is used if `CHALLENGE_FLAG` is unset. Every build makes a new key and new TLS randoms, so the capture is different each time; only the flag stays the same. The private key is never saved, and the generator refuses to write a capture that contains the flag in cleartext.
