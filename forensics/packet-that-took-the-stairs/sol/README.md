# The Packet That Took the Stairs Writeup

## Overview

The handout is a single capture, `stairs.pcap`. The description says a maintenance command crossed a low-MTU tunnel "in pieces" and tells us to use the corrected incident time from 94 Seconds Earlier. From that challenge we already know the incident:

| Value           | From Part 1        |
| --------------- | ------------------ |
| Incident ID     | `7319`             |
| Desk start time | `1782902525000` ms |
| Duration        | `94000` ms         |
| Zone            | `lobby-east`       |

The plan is to put the pieces back together, find the record for this incident, and read its receipt.

## The quick look that does not work

`strings` shows exactly one complete receipt:

```console
$ strings -n 12 stairs.pcap | grep -v tunnel-health
STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=READINESS_CHECK|receipt=CYBLTZ2026{l0w_M7U_l0ng_w4y_d0wn_n0w}|crc32=a002c2dc
```

It has the right incident, but it is not the answer. This datagram arrived whole, and its command is `READINESS_CHECK`. The one we want crossed the tunnel in pieces. Without the length filter, `strings` also prints hundreds of eight-character scraps like `P26{fr4gm` and `P41rS}|cr`, which is the real traffic.

## What is in the capture

Opening the capture in Wireshark, almost every one of the 313 packets is a 42-byte `Fragmented IP protocol` row carrying 8 bytes of payload. Set **View > Time Display Format > Seconds Since 1970-01-01** so the times can be compared with the Part 1 value.

Every fragment carries the same IPv4 ID, `0x94aa`, but they do not all belong together. Fourteen different hosts are sending:

```console
$ tshark -r stairs.pcap -Y "ip.flags.mf == 1 || ip.frag_offset > 0" -T fields -e ip.id | sort | uniq -c
    306 0x94aa
$ tshark -r stairs.pcap -Y "ip.flags.mf == 1 || ip.frag_offset > 0" -T fields -e ip.src | sort -u | wc -l
14
```

![Wireshark filtered on ip.id == 0x94aa in the incident's second: fragments from ten hosts interleaved, all with the same ID](evidence/01-fragments-one-id.png)

An IPv4 datagram is identified by source, destination, protocol and ID together, so these are fourteen separate datagrams that happen to share an ID. Ten of them are interleaved in the same second, and none arrive in offset order:

```console
$ tshark -r stairs.pcap -Y "ip.src == 10.26.3.27" -T fields -e frame.number -e frame.time_epoch -e ip.frag_offset -e ip.flags.mf -e ip.len | head -6
95	1782902525.006000000	3	True	28
105	1782902525.046000000	10	True	28
115	1782902525.086000000	17	True	28
125	1782902525.126000000	2	True	28
135	1782902525.166000000	9	True	28
146	1782902525.206000000	16	True	28
```

`ip.frag_offset` is the raw header field, which counts in 8-byte units, so `3` means byte 24. Each fragment is 28 bytes of IP: a 20-byte header and one 8-byte step of payload.

## Reassembling

Wireshark reassembles IPv4 fragments by itself and keys on the full source, destination, protocol and ID tuple, so the shared ID does not confuse it. The reassembled datagram is attached to the last fragment of each flow, which is why the Info column says `[Reassembled in #309]`.

The records are UDP to port 44101. Filtering on that leaves fifteen rows: the fourteen reassembled datagrams and the unfragmented one from earlier. To read them in the packet list, turn on **Edit > Preferences > Protocols > Data > Show data as text**, then expand `Data` in the details pane, right-click its `Text` line and choose **Apply as Column**.

![Wireshark filtered on udp.dstport == 44101 with the record text as a column: fourteen reassembled records and one unfragmented one](evidence/02-reassembled-records.png)

The same thing from the command line:

```console
$ tshark -r stairs.pcap -o data.show_as_text:TRUE -Y "udp.dstport == 44101" -T fields -e frame.number -e ip.src -e ip.fragment.count -e data.text
43	10.26.3.25	22	STAIR1|case_id=7991|desk_start_ms=1782816125000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{m0r3_fr4gm3n75_b17_w45_0N}|crc32=384d131a
44	10.26.3.33	22	STAIR1|case_id=7991|desk_start_ms=1782816125000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{mOr3_fr4gm3n75_bI7_w45_0N}|crc32=384d131a
85	10.26.3.28	21	STAIR1|case_id=7104|desk_start_ms=1782902400123|duration_ms=94000|zone=atrium|command=BLACKOUT_TEST|receipt=CYBLTZ2026{0n3_5741r_47_4_71m3_pl345}|crc32=e047efc1
86	10.26.3.34	21	STAIR1|case_id=7104|desk_start_ms=1782902400123|duration_ms=94000|zone=atrium|command=BLACKOUT_TEST|receipt=CYBLTZ2026{On3_5741r_47_4_71mE_pl345}|crc32=e047efc1
140	10.26.3.47		STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=READINESS_CHECK|receipt=CYBLTZ2026{l0w_M7U_l0ng_w4y_d0wn_n0w}|crc32=a002c2dc
304	10.26.3.21	22	STAIR1|case_id=7421|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-west|command=BLACKOUT_TEST|receipt=CYBLTZ2026{r3453mbl3_b3f0r3_y0u_r34d}|crc32=fd416ee2
305	10.26.3.22	22	STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{frAgm3n75_74k3_7h3_5T41rS}|crc32=4d77a334
306	10.26.3.23	22	STAIR1|case_id=7350|desk_start_ms=1782902525000|duration_ms=87000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{Off5375_c0m3_1n_E1gh75_0K}|crc32=cbd9d1b6
307	10.26.3.24	22	STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{fr4gm3nT5_7Ak3_7h3_5741rS}|crc32=4d77a334
308	10.26.3.26	22	STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{fr4gm3n7S_74k3_7h3_5741r5}|crc32=4d77a334
309	10.26.3.27	22	STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{fr4gm3n75_74k3_7h3_5741rS}|crc32=4d77a334
310	10.26.3.29	22	STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{fr4gm3n75_74kE_Th3_5741rS}|crc32=4d77a334
311	10.26.3.30	22	STAIR1|case_id=7350|desk_start_ms=1782902525000|duration_ms=87000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{0ff5375_c0m3_1n_31gh75_0K}|crc32=cbd9d1b6
312	10.26.3.31	22	STAIR1|case_id=7421|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-west|command=BLACKOUT_TEST|receipt=CYBLTZ2026{rE453mbl3_b3fOr3_y0u_r34d}|crc32=fd416ee2
313	10.26.3.32	22	STAIR1|case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|zone=lobby-east|command=BLACKOUT_TEST|receipt=CYBLTZ2026{fr4gm3n75_74k3_7h3_ST41rS}|crc32=4d77a334
```

The third column is the fragment count. It is empty for frame 140, the datagram that was never fragmented.

## Matching the incident from Part 1

Fifteen different receipts, so now the Part 1 values do the work. The other incidents are also rows of the Part 1 desk table:

- `7991` started exactly one day earlier.
- `7104` is in the atrium and started two minutes earlier.
- `7350` starts in the right second but ran for `87000` ms.
- `7421` has the right start and duration but is in `lobby-west`.
- Frame 140 is the unfragmented `READINESS_CHECK` already ruled out.

Filtering the reassembled records on the three Part 1 values and saving them for the next step:

```console
$ tshark -r stairs.pcap -o data.show_as_text:TRUE -Y 'udp.dstport == 44101 && ip.fragment.count && data.text contains "case_id=7319|desk_start_ms=1782902525000|duration_ms=94000|"' -T fields -e ip.src -e data.text > records.txt
$ cut -f1 records.txt
10.26.3.22
10.26.3.24
10.26.3.26
10.26.3.27
10.26.3.29
10.26.3.32
```

That leaves six records from six hosts that agree on every field except the receipt. The receipts are near-identical, each differing from the others in a couple of look-alike characters (`7`/`T`, `5`/`S`, `4`/`A`, `3`/`E`), so reading them does not help.

## Checking the CRC

All six end with the same `|crc32=4d77a334`. Six different records cannot share one checksum, so five of them were altered after the checksum was written. The field name says what to compute: a CRC-32 over the record up to, but not including, `|crc32=`.

```python
import zlib

for line in open("records.txt", "rb"):
    source, record = line.rstrip(b"\n").split(b"\t")
    body, _, stated = record.rpartition(b"|crc32=")
    computed = f"{zlib.crc32(body):08x}"
    verdict = "ok" if computed == stated.decode() else "BAD"
    print(source.decode(), body[-37:].decode(), computed, verdict)
```

```text
10.26.3.22 CYBLTZ2026{frAgm3n75_74k3_7h3_5T41rS} 8c555e4a BAD
10.26.3.24 CYBLTZ2026{fr4gm3nT5_7Ak3_7h3_5741rS} b076db86 BAD
10.26.3.26 CYBLTZ2026{fr4gm3n7S_74k3_7h3_5741r5} 97671bc0 BAD
10.26.3.27 CYBLTZ2026{fr4gm3n75_74k3_7h3_5741rS} 4d77a334 ok
10.26.3.29 CYBLTZ2026{fr4gm3n75_74kE_Th3_5741rS} 9e50f054 BAD
10.26.3.32 CYBLTZ2026{fr4gm3n75_74k3_7h3_ST41rS} 2b71a71f BAD
```

Only the record from `10.26.3.27` is intact. The other five are damaged copies.

The CRC on its own is not enough either: the other incidents each have one intact record too, so it only settles the question after the Part 1 values have been applied.

## Flag

```text
CYBLTZ2026{fr4gm3n75_74k3_7h3_5741rS}
```

## Solve script

`solve.py` does the same thing without Wireshark. It reads the PCAP records, groups fragments by source, destination, protocol and ID, places each payload at its byte offset, and prints the receipt of the one fragmented record that matches the Part 1 incident and passes its CRC-32.

```console
$ python solve.py stairs.pcap
CYBLTZ2026{fr4gm3n75_74k3_7h3_5741rS}
```

Grouping by the IPv4 ID alone would pile 306 fragments from fourteen hosts onto the same 22 offsets, which is why the full tuple matters when doing this by hand.
