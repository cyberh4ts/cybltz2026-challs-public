# Packet Kueh Writeup

## Overview

We get one file, `packet_kueh.pcap`. The description says seven wrappers are genuine and some are not, and quotes the courier's assembly card: start with record ID 0 and follow each record's next field until 255 (END).

So the capture holds a message chopped into seven pieces, mixed in with fakes. The job is to work out how to tell the fakes apart, throw them out, put the real pieces back in order, and decode the result.

## Finding the wrappers

Opening the capture in Wireshark shows 22 UDP packets. Some are background chatter (`delivery-status=warming` on port 5353, which Wireshark also flags as malformed mDNS; ignore it). The interesting ones carry a payload starting with `PKUEH|`, so filter for them:

```text
udp contains "PKUEH|"
```

That leaves 15 packets. Clicking any of them shows the payload in the bytes pane at the bottom right. Frame 4, for example, contains `PKUEH|0|4|Q1lCTFR|d2bea34d`:

![Wireshark with the PKUEH filter applied and frame 4 selected](evidence/02-wireshark-linked-id-zero.png)

Every wrapper follows the same layout:

```text
PKUEH | id | next | base64 piece | crc32
```

If you'd rather not click through 15 packets, tshark dumps them all at once:

```sh
tshark -r packet_kueh.pcap -Y 'udp contains "PKUEH|"' -T fields -e frame.number -e data.text -o data.show_as_text:TRUE
```

```text
1   PKUEH|6|2|cjVfYj|572a6f8e
2   PKUEH|2|5|FtZXIt|085b239a
4   PKUEH|0|4|Q1lCTFR|d2bea34d
5   PKUEH|5|3|Y29sZC|cd0239b2
7   PKUEH|3|255|wxbkd9|2f5dd16c
8   PKUEH|0|4|Y29sZC1|c44fce32
10  PKUEH|1|6|tsNHkz|1526ed52
11  PKUEH|4|1|rdWVoLX|09d40a1b
13  PKUEH|5|3|X2YxbG|21df8a16
14  PKUEH|3|255|1rdWVo|db8ec325
16  PKUEH|4|1|aMjAyNn|0e19e37f
17  PKUEH|1|6|dyb25n|d120aece
19  PKUEH|2|5|NmMHIz|bfa8b554
20  PKUEH|6|2|LXN0ZW|f4e8012a
22  PKUEH|20|255|dHJhaW5pbmctb3JkZXI=|a78b6bdc
```

A plain hex dump works too; the wrappers are readable ASCII in `xxd packet_kueh.pcap`:

![xxd output with the PKUEH wrappers visible in the text column](evidence/04-xxd-raw-wrappers.png)

## Throwing out the fakes

Here's the catch. Every ID from 0 to 6 shows up twice, with the same `next` link but a different Base64 piece. Frames 4 and 8 both claim to be record 0, for example. Picking the first or last copy of each ID gives you garbage.

The last field is the tell: eight hex digits on every wrapper is the shape of a CRC32, so check it. The checksum covers everything before the last `|`, as raw ASCII, and is written as eight lowercase hex digits. A few lines of Python check it:

```python
import zlib

prefix, crc = "PKUEH|0|4|Y29sZC1|c44fce32".rsplit("|", 1)
print(f"{zlib.crc32(prefix.encode()):08x}", crc)  # c44fce33 c44fce32
```

Frame 8 claims `c44fce32`, but the real CRC is `c44fce33`, so it's a fake. Frame 4 checks out. Running this over all 15 wrappers leaves 8 valid ones: exactly one per ID from 0 to 6, plus the odd one out, ID 20.

![Wireshark frame 8, the fake record 0 with the wrong CRC](evidence/03-wireshark-invalid-crc.png)

## Following the chain

Record 20 has a valid CRC but is a red herring. It's a one-record "training order" (`dHJhaW5pbmctb3JkZXI=` decodes to `training-order`) and nothing links to it, so following the chain from record 0 never reaches it.

![Wireshark frame 22, the valid but unrelated ID-20 training record](evidence/01-wireshark-training-record.png)

Starting at ID 0 and following `next` through the valid records gives:

```text
0 -> 4 -> 1 -> 6 -> 2 -> 5 -> 3 -> 255
```

Note this is neither capture order nor numeric order, so sorting the pieces won't work. Joining the pieces in chain order:

```text
Q1lCTFR + aMjAyNn + tsNHkz + cjVfYj + NmMHIz + X2YxbG + wxbkd9
= Q1lCTFRaMjAyNntsNHkzcjVfYjNmMHIzX2YxbGwxbkd9
```

## Getting the flag

Base64-decode the joined string:

```sh
echo Q1lCTFRaMjAyNntsNHkzcjVfYjNmMHIzX2YxbGwxbkd9 | base64 -d
```

```text
CYBLTZ2026{l4y3r5_b3f0r3_f1ll1nG}
```

## Solve script

`solve.py` does all of the above straight from the PCAP, with no dependencies beyond the Python standard library: parse the UDP payloads, drop anything with a bad CRC, walk the chain from 0, and decode.

```sh
python3 sol/solve.py distrib/packet_kueh.pcap
```
