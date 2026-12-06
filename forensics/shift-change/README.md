# Shift Change

A DNS-exfiltration forensics challenge on a building-management (BMS) VLAN. A compromised supervisory controller tars up its own config and leaks it out as a stream of DNS lookups, `<seq>.<base32-chunk>.bmscloud-sync.net`. Partway through, the controller's watchdog reboots it. The leak script keeps its byte position in the file (saved to flash every 8 chunks) but not its in-memory chunk counter, so after the reboot the counter restarts at `0000` **and** the few chunks since the last checkpoint are sent again. A player who reassembles naively (sort by counter, or merge the two counter runs) gets a corrupt archive; the fix is to drop the chunks the second boot repeats. The payload is a single bzip2 block. Concatenating the boots, merging them by counter, or decoding either boot alone fails to recover the password in the shipped handout.

Finding the exfil is quick on purpose: `station.log` names the controller and the window, and its one odd domain stands out next to simulated background traffic using recognizable DNS names and building-network protocols. The difficulty is the reboot, which players work out by reading the recovered script.

## Challenge Description

- Category: Forensics
- Difficulty: Medium
- Author: @eeugenewyj
- Files: `distrib/bms-vlan.pcap` (~5 minutes mirrored from the building-systems VLAN, 650 packets), `distrib/station.log` (the controller's recovered supervisor log, UTC)

> The night shift swears the Block C building controller did nothing unusual. Facilities disagree: it rebooted itself at 2am, and a config backup they never scheduled went out over the network first.
>
> The SOC mirrored the building-systems VLAN and pulled the controller's log. Work out what left the building and recover it. All timestamps are UTC.

No live service is required. The flag is the exfiltrated remote-access password.

## How It Works

`src/generate.py` builds the capture and the log with Scapy. The controller (`bms-ctl-c`, `10.20.30.12`) downloads the leak script `u.sh` over plain HTTP from a contractor laptop (`10.20.30.55`) and runs it. The script packs the station config with `tar -cjf`, then sends it 35 bytes at a time as base32 DNS lookups (A and AAAA for each chunk), storing its byte offset to flash every 8 chunks. The watchdog reboots the controller after 21 chunks (`0000` to `0014`); the second boot resumes from the last saved offset (byte 560) with the counter back at `0000`, so its first 5 chunks repeat the end of boot 1, and it finishes at `0032` (51 chunks). The flag is the `remoteAccess` password in the leaked `station.xml`.

## Intended Solve

1. Read `station.log` to find the controller, the contractor's `wget` of `u.sh` and the watchdog reboot.
2. Filter the controller's DNS to the odd `bmscloud-sync.net` lookups and keep the A queries.
3. Export `u.sh` from the HTTP traffic and read it: the counter lives only in memory, and the offset is saved to flash every 8 chunks.
4. Split the lookups into the two boots, drop the first 5 chunks of boot 2 (`21 mod 8 = 5`), and concatenate the base32-decoded bytes.
5. Decompress the bzip2 tar and read the password from `config/station.xml`.

Full writeup: [sol/README.md](sol/README.md).

## Design Notes

Built from research into how real DNS tunnelling looks on the wire (OilRig, Saitama, SUNBURST) and how BMS networks behave. DNS exfiltration from a building controller is fiction, but the mechanics are drawn from real cases:

- The leak fetches its script over plain HTTP from a contractor laptop, echoing the Target (2013) HVAC-vendor breach and the Google Wharf 7 (2013) controller-config theft.
- Chunks are base32 so DNS case-insensitivity can't corrupt them; a fresh name per lookup so the resolver cache never hides a query. Both are standard tunnelling behaviour.
- The controller's IP-ID counter runs across destinations and restarts at reboot. The capture models the other hosts with per-destination counters. The controller's A and AAAA lookups share a source port, while the workstation's use separate ports.
- After the reboot, the controller requests its DHCP lease, announces its address with ARP, syncs its clock using NTP, and broadcasts a BACnet I-Am. Its log uses the firmware build date until NTP corrects the clock.

## Layout

- `src/generate.py`: builds `distrib/bms-vlan.pcap` and `distrib/station.log`
- `src/_packets.py`: packet-building helpers (DNS, TCP, DHCP, ARP, NTP, BACnet, Modbus)
- `src/u.sh`: the leak script, embedded verbatim in the HTTP download in the capture
- `src/station/config/`: the station config that gets exfiltrated (`station.xml` holds `{{FLAG}}`)
- `src/requirements.txt`: pinned Scapy
- `sol/solve.py`: reference solver: reads only `distrib/`, prints the flag
- `sol/README.md`: solution writeup
- `distrib/bms-vlan.pcap`: player evidence
- `distrib/station.log`: player evidence

`generate.py` embeds `src/u.sh` in the capture's HTTP response and uses the script's domain, chunk size, and checkpoint interval when building the simulated DNS evidence.

## Deployment

Nothing to deploy: the handout is two static files served by CTFd.

To check the handout, run the solver (it needs the pinned Scapy from `src/requirements.txt`); it reads `distrib/bms-vlan.pcap` and prints the flag:

```sh
python sol/solve.py
```

## Flag Configuration

The flag is the `remoteAccess` password inside the leaked `station.xml`, carried (bzip2-compressed and base32-encoded) in the DNS queries. To change it, regenerate the handout and update `challenge.yml` to match:

```sh
python -m venv .venv && . .venv/bin/activate
pip install -r src/requirements.txt
CHALLENGE_FLAG='CYBLTZ2026{1tz_4Lw4y5_DNS}' python src/generate.py
python sol/solve.py
```

Generation is deterministic (fixed seed, fixed archive mtimes), so the capture is byte-identical on every build. The default flag is used if `CHALLENGE_FLAG` is unset.
