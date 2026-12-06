"""Reference solver for Print Spooler.

Reads only distrib/capture.pcap: pulls the printer's certificate out of the TLS
handshake, factors its modulus with Fermat's method (CVE-2022-26320), decrypts
the TLS_RSA_WITH_AES_256_GCM_SHA384 session, and prints the flag from the
printed PDF. Players would do the last part in Wireshark; it's reimplemented
here so the check needs no Wireshark install.
"""

import argparse
import hmac
import re
from math import isqrt
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from scapy.all import TCP, rdpcap

DIST = Path(__file__).resolve().parent.parent / "distrib"
IPP_PORT = 631
CIPHER_RSA_AES256_GCM_SHA384 = 0x009D
EXT_EXTENDED_MASTER_SECRET = 0x0017


def tcp_streams(pcap):
    """Reassemble the client->printer and printer->client byte streams."""
    segs, isn = {"c2s": {}, "s2c": {}}, {}
    for pkt in rdpcap(str(pcap)):
        if TCP not in pkt:
            continue
        direction = "c2s" if pkt[TCP].dport == IPP_PORT else "s2c"
        isn.setdefault(direction, pkt[TCP].seq)  # from the SYN / SYN-ACK
        if payload := bytes(pkt[TCP].payload):
            # relative to the ISN, so a stream that wraps past 2**32 still sorts
            segs[direction][(pkt[TCP].seq - isn[direction]) % 2**32] = payload
    return {d: b"".join(s[k] for k in sorted(s)) for d, s in segs.items()}


def tls_records(stream):
    i = 0
    while i + 5 <= len(stream):
        ctype, length = stream[i], int.from_bytes(stream[i + 3 : i + 5], "big")
        yield ctype, stream[i : i + 5], stream[i + 5 : i + 5 + length]
        i += 5 + length


def handshake_messages(records):
    """Plaintext handshake messages, up to the ChangeCipherSpec."""
    buf = b""
    for ctype, _, body in records:
        if ctype == 20:
            break
        if ctype == 22:
            buf += body
    i = 0
    while i + 4 <= len(buf):
        mtype, length = buf[i], int.from_bytes(buf[i + 1 : i + 4], "big")
        yield mtype, buf[i + 4 : i + 4 + length]
        i += 4 + length


def parse_server_hello(body):
    """Return (server random, cipher suite, set of extension types)."""
    random = body[2:34]
    i = 35 + body[34]  # skip the session id
    cipher = int.from_bytes(body[i : i + 2], "big")
    i += 3  # cipher suite, compression method
    exts, end = set(), i + 2 + int.from_bytes(body[i : i + 2], "big")
    i += 2
    while i < end:
        exts.add(int.from_bytes(body[i : i + 2], "big"))
        i += 4 + int.from_bytes(body[i + 2 : i + 4], "big")
    return random, cipher, exts


def fermat(n):
    a = isqrt(n) + 1  # n = p*q with p != q is never a perfect square
    for _ in range(1_000_000):
        b2 = a * a - n
        b = isqrt(b2)
        if b * b == b2:
            return a - b, a + b
        a += 1
    raise ValueError("primes are not close enough for Fermat")


def private_key(pub, p, q):
    d = pow(pub.e, -1, (p - 1) * (q - 1))
    return rsa.RSAPrivateNumbers(
        p,
        q,
        d,
        rsa.rsa_crt_dmp1(d, p),
        rsa.rsa_crt_dmq1(d, q),
        rsa.rsa_crt_iqmp(p, q),
        pub,
    ).private_key()


def prf_sha384(secret, label, seed, size):
    """TLS 1.2 PRF (RFC 5246 section 5) with SHA-384, as the suite requires."""
    out, a = b"", label + seed
    while len(out) < size:
        a = hmac.digest(secret, a, "sha384")
        out += hmac.digest(secret, a + label + seed, "sha384")
    return out[:size]


def decrypt_records(records, key, salt):
    """AES-GCM records after ChangeCipherSpec; the first one is Finished."""
    aead, seq, out, started = AESGCM(key), 0, [], False
    for ctype, header, body in records:
        if ctype == 20:
            started = True
            continue
        if not started:
            continue
        nonce, ct = salt + body[:8], body[8:]
        aad = seq.to_bytes(8, "big") + header[:3] + (len(ct) - 16).to_bytes(2, "big")
        out.append((ctype, aead.decrypt(nonce, ct, aad)))
        seq += 1
    return out


def solve(pcap):
    streams = tcp_streams(pcap)
    c_recs = list(tls_records(streams["c2s"]))
    s_recs = list(tls_records(streams["s2c"]))
    c_hs = dict(handshake_messages(c_recs))
    s_hs = dict(handshake_messages(s_recs))

    client_random = c_hs[1][2:34]
    server_random, cipher, exts = parse_server_hello(s_hs[2])
    if cipher != CIPHER_RSA_AES256_GCM_SHA384:
        raise SystemExit(f"unexpected cipher suite 0x{cipher:04x}")
    if EXT_EXTENDED_MASTER_SECRET in exts:
        raise SystemExit(
            "session uses extended master secret; solver doesn't handle it"
        )

    certs = s_hs[11]
    cert_len = int.from_bytes(certs[3:6], "big")
    cert = x509.load_der_x509_certificate(certs[6 : 6 + cert_len])
    print(f"certificate: {cert.subject.rfc4514_string()}")
    pub = cert.public_key().public_numbers()
    p, q = fermat(pub.n)
    print(f"Fermat: q - p = {q - p}")
    key = private_key(pub, p, q)

    cke = c_hs[16]
    premaster = key.decrypt(
        cke[2 : 2 + int.from_bytes(cke[:2], "big")], padding.PKCS1v15()
    )
    master = prf_sha384(premaster, b"master secret", client_random + server_random, 48)
    # key block: client key, server key (32 bytes each), client salt (4)
    block = prf_sha384(master, b"key expansion", server_random + client_random, 68)
    c_key, c_salt = block[:32], block[64:68]

    request = b"".join(
        data for ctype, data in decrypt_records(c_recs, c_key, c_salt) if ctype == 23
    )

    head, _, body = request.partition(b"\r\n\r\n")
    print(head.split(b"\r\n")[0].decode())
    pdf = body[body.index(b"%PDF") :]
    match = re.search(rb"CYBLTZ2026\{[^}]+\}", pdf)
    if not match:
        raise SystemExit("flag not found in the printed document")
    # undo PDF string escaping: \( \) \\ in the content stream
    return pdf, re.sub(rb"\\(.)", rb"\1", match.group()).decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pcap", nargs="?", type=Path, default=DIST / "capture.pcap")
    parser.add_argument("--pdf", type=Path, help="also save the printed PDF here")
    args = parser.parse_args()
    pdf, flag = solve(args.pcap)
    if args.pdf:
        args.pdf.write_bytes(pdf)
    print(flag)


if __name__ == "__main__":
    main()
