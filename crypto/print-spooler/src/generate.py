"""Build the Print Spooler handout: distrib/capture.pcap.

The printer's RSA key is generated the way the Rambus SafeZone module behind
CVE-2022-26320 did it: one random prime p, then q = the next prime after p.
A real TLS 1.2 session is run in memory with Python's ssl module (the printer
side only offers RSA key exchange, as an old embedded stack would), and the
raw TLS bytes are wrapped in TCP/IP packets. The private key is never saved,
and the TLS randoms come from OpenSSL, so every build produces a new
capture; only the flag stays the same.
"""

import argparse
import datetime
import ipaddress
import os
import secrets
import ssl
import struct
import tempfile
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from scapy.all import DNS, DNSRR, DNSRRSRV, IP, TCP, UDP, Ether, Raw, wrpcap

HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "distrib"
DEFAULT_FLAG = "CYBLTZ2026{pr1nt3r_spYw4re}"

PRINTER_IP = "10.20.3.21"
PRINTER_MAC = "08:00:37:5c:21:9e"  # 08:00:37 is Fuji Xerox's OUI
CLIENT_IP = "10.20.3.57"
CLIENT_MAC = "3c:52:82:a7:10:4d"
PRINTER_HOST = "FX-DPC3555-3F"
PRINTER_FQDN = f"{PRINTER_HOST}.local"
PRINTER_MODEL = "FUJI XEROX DocuPrint C3555 d"
IPP_PORT = 631
MSS = 1448
RSA_BITS = 2048
RSA_E = 65537
JOB_ID = 318
START = datetime.datetime(2026, 12, 1, 9, 42, 7, tzinfo=datetime.timezone.utc)

# OpenSSL's SSL_OP_NO_EXTENDED_MASTER_SECRET. Pre-2022 printer TLS stacks
# commonly lack RFC 7627, and leaving it out keeps the key schedule to the
# plain TLS 1.2 "master secret" derivation.
OP_NO_EXTENDED_MASTER_SECRET = 0x1


def is_probable_prime(n, rounds=40):
    if n < 2:
        return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        x = pow(secrets.randbelow(n - 3) + 2, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def next_prime(n):
    n |= 1
    while not is_probable_prime(n):
        n += 2
    return n


def weak_rsa_key():
    """CVE-2022-26320 key generation: q is the first prime after p."""
    half = RSA_BITS // 2
    while True:
        p = next_prime(secrets.randbits(half) | (0b11 << (half - 2)))
        q = next_prime(p + 2)
        phi = (p - 1) * (q - 1)
        if phi % RSA_E:
            break
    d = pow(RSA_E, -1, phi)
    return rsa.RSAPrivateNumbers(
        p,
        q,
        d,
        rsa.rsa_crt_dmp1(d, p),
        rsa.rsa_crt_dmq1(d, q),
        rsa.rsa_crt_iqmp(p, q),
        rsa.RSAPublicNumbers(RSA_E, p * q),
    ).private_key()


def self_signed_cert(key):
    """A long-lived self-signed device certificate, created before the firmware fix."""
    name = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "SG"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "FUJI XEROX Co., Ltd."),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, PRINTER_MODEL),
            x509.NameAttribute(NameOID.COMMON_NAME, PRINTER_HOST),
        ]
    )
    not_before = datetime.datetime(2021, 6, 14, 3, 12, 40, tzinfo=datetime.timezone.utc)
    return (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(not_before)
        .not_valid_after(not_before + datetime.timedelta(days=3650))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName(PRINTER_HOST),
                    x509.IPAddress(ipaddress.ip_address(PRINTER_IP)),
                ]
            ),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )


def pdf_escape(text):
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def memo_pdf(flag):
    """A one-page PDF, written by hand so the build needs no PDF library."""
    lines = [
        (20, "CyberBlitz 2026 Finals"),
        (11, ""),
        (11, "Scoreboard admin passphrase:"),
        # 451 pt of A4 width between the margins; 1.015 em (the @ sign) is
        # Helvetica's widest ASCII glyph, so long flags shrink to fit the page
        (min(16, int(451 / (1.015 * len(flag)))), flag),
    ]
    ops = ["BT", "72 760 Td"]
    for size, text in lines:
        ops.append(f"/F1 {size} Tf")
        ops.append(f"({pdf_escape(text)}) Tj")
        ops.append(f"0 -{size + 10} Td")
    ops.append("ET")
    stream = "\n".join(ops).encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    out += b"startxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)


def ipp_attr(tag, name, value):
    name = name.encode()
    return (
        bytes([tag])
        + struct.pack(">H", len(name))
        + name
        + struct.pack(">H", len(value))
        + value
    )


def ipp_print_job(document):
    uri = f"ipps://{PRINTER_FQDN}:{IPP_PORT}/ipp/print".encode()
    header = struct.pack(">BBHI", 2, 0, 0x0002, 1)  # IPP/2.0 Print-Job
    attrs = (
        b"\x01"
        + ipp_attr(0x47, "attributes-charset", b"utf-8")
        + ipp_attr(0x48, "attributes-natural-language", b"en-sg")
        + ipp_attr(0x45, "printer-uri", uri)
        + ipp_attr(0x42, "requesting-user-name", b"jtan")
        + ipp_attr(0x42, "job-name", b"finals-ops-memo.pdf")
        + ipp_attr(0x49, "document-format", b"application/pdf")
        + b"\x02"
        + ipp_attr(0x21, "copies", struct.pack(">i", 1))
        + ipp_attr(0x44, "sides", b"one-sided")
        + b"\x03"
    )
    body = header + attrs + document
    head = (
        "POST /ipp/print HTTP/1.1\r\n"
        f"Host: {PRINTER_FQDN}:{IPP_PORT}\r\n"
        "User-Agent: CUPS/2.4.7 (Linux 6.8.0-49-generic; x86_64) IPP/2.0\r\n"
        "Content-Type: application/ipp\r\n"
        f"Content-Length: {len(body)}\r\n"
        "\r\n"
    ).encode()
    return head + body


def ipp_response():
    body = (
        struct.pack(">BBHI", 2, 0, 0x0000, 1)
        + b"\x01"
        + ipp_attr(0x47, "attributes-charset", b"utf-8")
        + ipp_attr(0x48, "attributes-natural-language", b"en-sg")
        + b"\x02"
        + ipp_attr(
            0x45, "job-uri", f"ipps://{PRINTER_FQDN}/ipp/print/{JOB_ID}".encode()
        )
        + ipp_attr(0x21, "job-id", struct.pack(">i", JOB_ID))
        + ipp_attr(0x23, "job-state", struct.pack(">i", 3))
        + b"\x03"
    )
    head = (
        "HTTP/1.1 200 OK\r\n"
        "Server: FX-IPP/1.57.6\r\n"
        "Content-Type: application/ipp\r\n"
        f"Content-Length: {len(body)}\r\n"
        "\r\n"
    ).encode()
    return head + body


class TLSPair:
    """A TLS client and server talking through memory BIOs; records each flight."""

    def __init__(self, key, cert):
        server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        server_ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        server_ctx.set_ciphers("AES256-GCM-SHA384")  # TLS_RSA_WITH_AES_256_GCM_SHA384
        server_ctx.options |= ssl.OP_NO_TICKET | OP_NO_EXTENDED_MASTER_SECRET
        # load_cert_chain only takes a path, so the key sits in a 0600 temp
        # file for this one call and is deleted straight after.
        with tempfile.NamedTemporaryFile() as pem:
            pem.write(cert.public_bytes(serialization.Encoding.PEM))
            pem.write(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.TraditionalOpenSSL,
                    serialization.NoEncryption(),
                )
            )
            pem.flush()
            server_ctx.load_cert_chain(pem.name)

        client_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        client_ctx.check_hostname = False
        client_ctx.verify_mode = ssl.CERT_NONE  # printers ship self-signed certs
        # Python's own default list drops RSA key exchange, and some distro
        # crypto policies drop it from OpenSSL's DEFAULT too, so name it
        # explicitly, like the CUPS/GnuTLS client this stands in for.
        client_ctx.set_ciphers("DEFAULT:AES256-GCM-SHA384")

        self.c_in, self.c_out = ssl.MemoryBIO(), ssl.MemoryBIO()
        self.s_in, self.s_out = ssl.MemoryBIO(), ssl.MemoryBIO()
        self.client = client_ctx.wrap_bio(
            self.c_in, self.c_out, server_hostname=PRINTER_FQDN
        )
        self.server = server_ctx.wrap_bio(self.s_in, self.s_out, server_side=True)
        self.flights = []  # (direction, bytes); direction "c2s" or "s2c"

    def _pump(self):
        moved = False
        if data := self.c_out.read():
            self.flights.append(("c2s", data))
            self.s_in.write(data)
            moved = True
        if data := self.s_out.read():
            self.flights.append(("s2c", data))
            self.c_in.write(data)
            moved = True
        return moved

    def handshake(self):
        done = {"c": False, "s": False}
        for _ in range(20):
            for side, obj in (("c", self.client), ("s", self.server)):
                if not done[side]:
                    try:
                        obj.do_handshake()
                        done[side] = True
                    except ssl.SSLWantReadError:
                        pass
            self._pump()
            if all(done.values()):
                break
        if not all(done.values()):
            raise RuntimeError("TLS handshake did not complete")

    def send(self, sender, data):
        """Write data from one side and check the other side reads it back."""
        src, dst = (
            (self.client, self.server) if sender == "c" else (self.server, self.client)
        )
        src.write(data)
        self._pump()
        got = b""
        while len(got) < len(data):
            try:
                got += dst.read(65536)
            except ssl.SSLWantReadError:
                if not self._pump():
                    break
        if got != data:
            raise RuntimeError("TLS round trip mismatch")

    def close(self):
        for obj in (self.client, self.server):
            try:
                obj.unwrap()
            except (ssl.SSLWantReadError, ssl.SSLError):
                pass
            self._pump()


def mdns_announcement():
    """DNS-SD announcement for the printer's IPPS service, as Bonjour printers send."""
    svc = "_ipps._tcp.local."
    inst = f"{PRINTER_MODEL} ({PRINTER_HOST}).{svc}"
    host = f"{PRINTER_FQDN}."
    txt = [
        b"txtvers=1",
        b"qtotal=1",
        b"rp=ipp/print",
        f"ty={PRINTER_MODEL}".encode(),
        b"product=(DocuPrint C3555 d)",
        f"adminurl=https://{PRINTER_FQDN}/".encode(),
        b"note=Level 3 Ops Room",
        b"pdl=application/pdf,image/urf,application/postscript",
        b"TLS=1.2",
        f"UUID=4f1a2c80-3d55-11eb-8a1e-{PRINTER_MAC.replace(':', '')}".encode(),
    ]
    answers = [
        DNSRR(rrname=svc, type="PTR", ttl=4500, rdata=inst),
        DNSRRSRV(rrname=inst, ttl=120, target=host, port=IPP_PORT, cacheflush=1),
        DNSRR(rrname=inst, type="TXT", ttl=4500, rdata=txt, cacheflush=1),
        DNSRR(rrname=host, type="A", ttl=120, rdata=PRINTER_IP, cacheflush=1),
    ]
    dns = DNS(qr=1, aa=1, rd=0, qd=[], an=answers)
    return (
        Ether(src=PRINTER_MAC, dst="01:00:5e:00:00:fb")
        / IP(src=PRINTER_IP, dst="224.0.0.251", ttl=255)
        / UDP(sport=5353, dport=5353)
        / dns
    )


def build_capture(flights):
    mdns = mdns_announcement()
    mdns.time = START.timestamp()
    packets = [mdns]

    cport = 49000 + secrets.randbelow(15000)
    # direction -> (src MAC, src IP, src port, dst MAC, dst IP, dst port, window)
    ends = {
        "c2s": (CLIENT_MAC, CLIENT_IP, cport, PRINTER_MAC, PRINTER_IP, IPP_PORT, 64240),
        "s2c": (PRINTER_MAC, PRINTER_IP, IPP_PORT, CLIENT_MAC, CLIENT_IP, cport, 29200),
    }
    seq = {"c2s": secrets.randbits(32), "s2c": secrets.randbits(32)}
    other = {"c2s": "s2c", "s2c": "c2s"}

    def seg(direction, flags, payload=b"", gap=0.0002):
        smac, sip, sport, dmac, dip, dport, window = ends[direction]
        pkt = (
            Ether(src=smac, dst=dmac)
            / IP(src=sip, dst=dip)
            / TCP(
                sport=sport,
                dport=dport,
                seq=seq[direction],
                ack=seq[other[direction]] if "A" in flags else 0,
                flags=flags,
                window=window,
                options=[("MSS", MSS)] if "S" in flags else [],
            )
        )
        if payload:
            pkt = pkt / Raw(payload)
        pkt.time = packets[-1].time + gap
        packets.append(pkt)
        syn_or_fin = "S" in flags or "F" in flags
        seq[direction] = (seq[direction] + len(payload) + syn_or_fin) % 2**32

    seg("c2s", "S", gap=2.37)
    seg("s2c", "SA", gap=0.0011)
    seg("c2s", "A", gap=0.0002)
    for direction, data in flights:
        for i in range(0, len(data), MSS):
            seg(direction, "PA", data[i : i + MSS], gap=0.0006)
        seg(other[direction], "A", gap=0.0003)
    seg("c2s", "FA", gap=0.004)
    seg("s2c", "FA", gap=0.0009)
    seg("c2s", "A", gap=0.0002)
    return packets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DIST / "capture.pcap")
    args = parser.parse_args()
    flag = os.environ.get("CHALLENGE_FLAG", DEFAULT_FLAG)
    if not flag.isascii():
        raise SystemExit("flag must be ASCII: the memo uses a built-in PDF font")

    key = weak_rsa_key()
    cert = self_signed_cert(key)
    tls = TLSPair(key, cert)
    tls.handshake()
    tls.send("c", ipp_print_job(memo_pdf(flag)))
    tls.send("s", ipp_response())
    tls.close()

    packets = build_capture(tls.flights)
    if flag.encode() in b"".join(bytes(p) for p in packets):
        raise SystemExit("flag leaked in cleartext")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    wrpcap(str(args.out), packets)
    print(f"wrote {args.out} ({len(packets)} packets)")


if __name__ == "__main__":
    main()
