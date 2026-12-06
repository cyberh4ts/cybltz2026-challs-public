"""Packet-building helpers for the Shift Change forensics handout.

These produce a capture of one building-management VLAN. Everything here is ordinary
link/IP/UDP/TCP framing; the scenario is assembled in generate.py.
"""

import random

from scapy.all import (
    ARP,
    BOOTP,
    DHCP,
    DNS,
    DNSQR,
    DNSRR,
    DNSRRSOA,
    IP,
    TCP,
    UDP,
    Ether,
    Raw,
    wrpcap,
)

RESOLVER = "10.20.30.1"
CONTROLLER = "10.20.30.12"
AHU = "10.20.30.21"
METER = "10.20.30.22"
OPS = "10.20.30.40"
LAPTOP = "10.20.30.55"

# IP -> (MAC, TTL, IP-ID style modeled for this capture)
LAN = {
    RESOLVER: ("00:1b:54:3e:91:c0", 64, "per-dst"),  # gateway + dnsmasq resolver
    CONTROLLER: ("00:90:e8:6c:21:4f", 255, "global"),  # bms-ctl-c (Moxa/embedded)
    AHU: ("00:e0:4c:68:0a:15", 255, "global"),  # AHU-C1 BACnet controller
    METER: ("00:e0:4c:81:3b:d2", 255, "global"),  # MTR-C-01 Modbus meter
    OPS: ("d8:9e:f3:72:b4:08", 128, "per-dst"),  # OPS-WS-02 (Windows)
    LAPTOP: ("e8:6a:64:19:c7:5e", 128, "per-dst"),  # contractor laptop
}
BCAST_MAC = "ff:ff:ff:ff:ff:ff"


def _dst_mac(dst):
    if dst == "255.255.255.255" or dst.endswith(".255"):
        return BCAST_MAC
    return LAN[dst][0] if dst in LAN else LAN[RESOLVER][0]


class Capture:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.packets = []
        self._remote_ttl = {}

    def _ttl(self, src):
        if src in LAN:
            return LAN[src][1]
        if src not in self._remote_ttl:
            self._remote_ttl[src] = self.rng.choice([49, 52, 53, 54, 56, 57])
        return self._remote_ttl[src]

    def port(self):
        return self.rng.randrange(32768, 61000)

    # --- emit ----------------------------------------------------------
    # IP ids are assigned later in write(), in capture order; leave a placeholder.
    def emit(self, src, dst, l4, t):
        src_mac = LAN[src][0] if src in LAN else LAN[RESOLVER][0]
        pkt = (
            Ether(src=src_mac, dst=_dst_mac(dst))
            / IP(src=src, dst=dst, ttl=self._ttl(src), id=0, flags="DF")
            / l4
        )
        pkt.time = t
        self.packets.append(pkt)

    def emit_l2(self, src_mac, dst_mac, l3, t):
        pkt = Ether(src=src_mac, dst=dst_mac) / l3
        pkt.time = t
        self.packets.append(pkt)

    def write(self, path, resets=None):
        """Sort by time, assign IP ids in capture order, and write.

        Each embedded device (an lwIP-style 'global' host) uses one IP-ID counter
        across all destinations, restarting at each boot given in `resets`; it is
        keyed on source MAC so its boot DHCP request (sent from 0.0.0.0) counts too.
        The remaining hosts use per-destination counters. Assigning in time order
        keeps each counter in sequence through the capture."""
        self.packets.sort(key=lambda p: float(p.time))
        resets = resets or {}
        glob = {}  # global host mac -> [current id, [sorted reset times]]
        for ip, (mac, _, style) in LAN.items():
            if style == "global":
                glob[mac] = [self.rng.randrange(65536), sorted(resets.get(ip, []))]
        perdst = {}  # (src ip, dst ip) -> current id
        for pkt in self.packets:
            if not pkt.haslayer(IP):
                continue
            mac = pkt[Ether].src
            ip = pkt[IP]
            if mac in glob:
                cur, boundaries = glob[mac]
                while boundaries and float(pkt.time) >= boundaries[0]:
                    cur = self.rng.randrange(65536)  # reboot: counter restarts
                    boundaries.pop(0)
                glob[mac] = [(cur + 1) % 65536, boundaries]
            else:
                key = (ip.src, ip.dst)
                if key not in perdst:
                    perdst[key] = self.rng.randrange(65536)
                cur = perdst[key]
                perdst[key] = (cur + 1) % 65536
            ip.id = cur
        wrpcap(str(path), self.packets)


# --- DNS -------------------------------------------------------------------


def _soa(zone):
    return DNSRRSOA(
        rrname=zone,
        ttl=900,
        mname=f"ns1.{zone}",
        rname=f"hostmaster.{zone}",
        serial=2026110701,
        refresh=7200,
        retry=900,
        expire=1209600,
        minimum=300,
    )


def dns_lookup(cap, client, qname, addr, t, *, soa_zone=None, one_socket=True):
    """Look up an IPv4-only name through the resolver using A and AAAA queries.

    one_socket mirrors the Linux stub resolver (A and AAAA share a source port);
    pass False for the Windows workstation (a port per query).

    Returns the timestamp of the last reply (when the lookup "completes").
    """
    rng = cap.rng
    base_port = cap.port()
    last_reply = t
    for i, qtype in enumerate(("A", "AAAA")):
        port = base_port if (one_socket or i == 0) else cap.port()
        txid = rng.randrange(65536)
        sent = t + i * rng.uniform(1e-5, 2e-4)
        q = DNSQR(qname=qname, qtype=qtype)
        cap.emit(
            client,
            RESOLVER,
            UDP(sport=port, dport=53) / DNS(id=txid, rd=1, qd=q),
            sent,
        )
        reply = DNS(id=txid, qr=1, rd=1, ra=1, qd=q)
        if qtype == "A":
            reply.an = DNSRR(rrname=qname, type="A", ttl=60, rdata=addr)
        elif soa_zone:
            reply.ns = _soa(soa_zone)
        reply_t = sent + rng.uniform(0.018, 0.075)
        cap.emit(RESOLVER, client, UDP(sport=53, dport=port) / reply, reply_t)
        last_reply = max(last_reply, reply_t)
    return last_reply


# --- minimal TCP conversation ---------------------------------------------


def tcp_session(cap, cli, srv, dport, segments, t0, *, sport=None):
    """A complete TCP conversation: handshake, data segments, teardown.

    segments: list of (sender_ip, payload_bytes). Returns the end timestamp.
    """
    rng = cap.rng
    sport = sport or cap.port()
    seq = {cli: rng.randrange(2**32), srv: rng.randrange(2**32)}
    peer = {cli: srv, srv: cli}
    pr = {cli: (sport, dport), srv: (dport, sport)}
    t = t0

    def seg(sender, flags, payload=b""):
        nonlocal t
        s, d = pr[sender]
        pkt = TCP(
            sport=s,
            dport=d,
            flags=flags,
            seq=seq[sender],
            ack=seq[peer[sender]] if "A" in flags else 0,
            window=502 if sender == srv else 1026,
        )
        if "S" in flags:
            pkt.options = [("MSS", 1460)]
        if payload:
            pkt = pkt / Raw(payload)
        cap.emit(sender, peer[sender], pkt, t)
        advance = len(payload) + int("S" in flags or "F" in flags)
        seq[sender] = (seq[sender] + advance) % 2**32
        t += rng.uniform(0.0004, 0.0035)

    seg(cli, "S")
    seg(srv, "SA")
    seg(cli, "A")
    for sender, payload in segments:
        for off in range(0, max(1, len(payload)), 1460):
            seg(sender, "PA", payload[off : off + 1460])
        seg(peer[sender], "A")
        t += rng.uniform(0.002, 0.05)
    seg(cli, "FA")
    seg(srv, "FA")
    seg(cli, "A")
    return t


# --- boot-time L2/L3 chatter ----------------------------------------------


def dhcp_renew(cap, ip, t):
    mac = LAN[ip][0]
    xid = cap.rng.randrange(2**32)
    chaddr = bytes.fromhex(mac.replace(":", ""))
    request = (
        UDP(sport=68, dport=67)
        / BOOTP(op=1, xid=xid, chaddr=chaddr, flags=0x8000)
        / DHCP(
            options=[
                ("message-type", "request"),
                ("requested_addr", ip),
                ("hostname", "bms-ctl-c"),
                ("param_req_list", [1, 3, 6, 42, 15]),
                "end",
            ]
        )
    )
    cap.emit_l2(
        mac, BCAST_MAC, IP(src="0.0.0.0", dst="255.255.255.255", ttl=64) / request, t
    )
    ack = (
        UDP(sport=67, dport=68)
        / BOOTP(op=2, xid=xid, yiaddr=ip, chaddr=chaddr, flags=0x8000)
        / DHCP(
            options=[
                ("message-type", "ack"),
                ("server_id", RESOLVER),
                ("lease_time", 86400),
                ("subnet_mask", "255.255.255.0"),
                ("router", RESOLVER),
                ("name_server", RESOLVER),
                "end",
            ]
        )
    )
    cap.emit(RESOLVER, "255.255.255.255", ack, t + cap.rng.uniform(0.002, 0.01))


def arp_announce(cap, ip, t):
    """Gratuitous ARP: the controller announcing its address after boot."""
    mac = LAN[ip][0]
    cap.emit_l2(mac, BCAST_MAC, ARP(op=1, hwsrc=mac, psrc=ip, pdst=ip), t)


def _ntp_ts(unix_t):
    """Encode a UNIX time as a 64-bit NTP timestamp (seconds since 1900)."""
    secs = int(unix_t) + 2208988800
    frac = int((unix_t - int(unix_t)) * (1 << 32))
    return secs.to_bytes(4, "big") + frac.to_bytes(4, "big")


def ntp_sync(cap, ip, t, client_clock=None):
    # fixed-layout NTP (scapy's NTP timestamp defaults are not deterministic).
    # client_clock overrides the client's transmit time when its clock is wrong
    # (e.g. straight after a reboot, before this very exchange corrects it).
    port = cap.port()
    rtt = cap.rng.uniform(0.004, 0.02)
    cc = t if client_clock is None else client_clock
    xmit = _ntp_ts(cc)  # client transmit timestamp (client's own clock)
    recv = _ntp_ts(t + rtt / 2)  # server receive (correct UTC)
    srv_xmit = _ntp_ts(t + rtt * 0.6)  # server transmit (correct UTC)
    ref = _ntp_ts(t - 64)  # server last synced ~1 min ago
    req = bytes([0x23, 0, 0, 0]) + bytes(36) + xmit  # v4, mode 3 (client)
    rsp = (
        bytes([0x24, 0x03, 0x06, 0xEC])  # v4, mode 4 (server), stratum 3
        + bytes(8)  # root delay / dispersion
        + b"GPS\x00"  # reference id
        + ref
        + xmit  # origin = client's transmit
        + recv
        + srv_xmit
    )
    cap.emit(ip, RESOLVER, UDP(sport=port, dport=123) / Raw(req), t)
    cap.emit(RESOLVER, ip, UDP(sport=123, dport=port) / Raw(rsp), t + rtt)


def bacnet_iam(cap, ip, t):
    """A BACnet/IP I-Am broadcast (BVLC/NPDU/APDU) on UDP 47808."""
    instance = {CONTROLLER: 3012, AHU: 3021}[ip]
    apdu = (
        bytes([0x10, 0x00, 0xC4, 0x02])
        + instance.to_bytes(3, "big")
        # max-apdu=1476, segmentation=no-segmentation(3), vendor-id=0
        + bytes([0x22, 0x05, 0xC4, 0x91, 0x03, 0x21, 0x00])
    )
    npdu = bytes([0x01, 0x20, 0xFF, 0xFF, 0x00, 0xFF])
    bvlc = bytes([0x81, 0x0B, 0x00, 0x00])
    payload = bytearray(bvlc + npdu + apdu)
    payload[2:4] = len(payload).to_bytes(2, "big")
    cap.emit(ip, "10.20.30.255", UDP(sport=47808, dport=47808) / Raw(bytes(payload)), t)


def modbus_poll(cap, cli, srv, start_reg, count, t, *, tid):
    """Modbus/TCP read-holding-registers request + response on port 502."""
    sport = cap.port()
    req = bytes(
        [
            tid >> 8,
            tid & 0xFF,
            0,
            0,
            0,
            6,
            1,
            3,
            start_reg >> 8,
            start_reg & 0xFF,
            0,
            count,
        ]
    )
    vals = bytes([(cap.rng.randrange(256)) for _ in range(count * 2)])
    rsp = bytes([tid >> 8, tid & 0xFF, 0, 0, 0, 3 + count * 2, 1, 3, count * 2]) + vals
    tcp_session(cap, cli, srv, 502, [(cli, req), (srv, rsp)], t, sport=sport)
