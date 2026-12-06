"""Reference solver for Shift Change.

Reconstructs the exfiltrated archive from the capture alone and prints the flag.
Reads only the handout files in distrib/.
"""

import argparse
import base64
import bz2
import io
import re
import sys
import tarfile
import xml.etree.ElementTree as ET
from pathlib import Path

from scapy.all import DNS, DNSQR, IP, rdpcap

DOMAIN = "bmscloud-sync.net"
CONTROLLER = "10.20.30.12"
LABEL_RE = re.compile(
    rf"([0-9a-f]{{4}})\.([a-z2-7]+)\.{re.escape(DOMAIN)}\.?", re.IGNORECASE
)


def b32_decode(label):
    pad = "=" * (-len(label) % 8)
    return base64.b32decode(label.upper() + pad)


def extract(pcap):
    """Return (timestamp, sequence, decoded chunk) tuples in time order."""
    out = []
    for pkt in rdpcap(str(pcap)):
        if not (pkt.haslayer(DNS) and pkt.haslayer(DNSQR) and pkt.haslayer(IP)):
            continue
        dns = pkt[DNS]
        # each lookup goes out as an A and an AAAA query; count the A query once
        if dns.qr != 0 or pkt[IP].src != CONTROLLER or pkt[DNSQR].qtype != 1:
            continue
        m = LABEL_RE.fullmatch(pkt[DNSQR].qname.decode("ascii", errors="replace"))
        if not m:
            continue
        out.append((float(pkt.time), int(m.group(1), 16), b32_decode(m.group(2))))
    return sorted(out)


def split_sessions(queries, gap=5.0):
    """The controller reboots mid-transfer; queries pause for the boot, then the
    counter restarts at 0. Split on that gap (queries are otherwise ~1s apart)."""
    sessions, cur, last_t = [], [], None
    for t, seq, data in queries:
        if last_t is not None and t - last_t > gap:
            sessions.append(cur)
            cur = []
        cur.append((seq, data))
        last_t = t
    if cur:
        sessions.append(cur)
    return sessions


def reassemble(sessions):
    """Order each session by sequence, then drop the resent tail after the reboot.

    The script checkpoints its file position every 8 chunks, so on resume it
    repeats the chunks between the last checkpoint and the crash. Those appear
    as byte-identical chunks at the start of the next session.
    """
    data = b""
    prev_tail = []
    for s in sessions:
        ordered = [d for _, d in sorted(dict(s).items())]
        # drop any leading chunks that duplicate the end of the previous session
        start = 0
        for k in range(1, min(len(ordered), len(prev_tail)) + 1):
            if ordered[:k] == prev_tail[-k:]:
                start = k
        data += b"".join(ordered[start:])
        prev_tail = ordered
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--pcap",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "distrib" / "bms-vlan.pcap",
    )
    args = ap.parse_args()

    queries = extract(args.pcap)
    sessions = split_sessions(queries)
    print(
        f"{len(queries)} exfil queries in {len(sessions)} session(s): "
        f"{[len(s) for s in sessions]}"
    )

    archive = reassemble(sessions)
    try:
        raw = bz2.decompress(archive)
    except (OSError, ValueError) as e:
        sys.exit(f"decompression failed ({e}); reconstruction is wrong")

    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        station = tar.extractfile("config/station.xml").read()
    # read the exfiltrated remote-access password (XML-decoded, so any flag is safe)
    account = ET.fromstring(station).find(".//remoteAccess/account")
    flag = account.get("password")
    print(f"recovered {len(archive)} compressed -> {len(raw)} bytes")
    print("FLAG:", flag)


if __name__ == "__main__":
    main()
