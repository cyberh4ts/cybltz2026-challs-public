# CYBERBLITZ 2026 Challenges

Challenges, source code and writeups from CYBERBLITZ 2026, the CTF run by SIT CYBERH4TS. The event is over and its servers are offline, so the flags are in each `challenge.yml` and every challenge with a server can be run locally with Docker.

## Running a Challenge

Each challenge folder has a `README.md` with notes on how it was built and hosted, a `challenge.yml` with the description, flag and hints players saw, a `distrib/` folder with the files players were given, and a `sol/` folder with the writeup. Challenges with a server have a `compose.yaml`:

```sh
cd web/folio
docker compose up --build --wait
```

The service listens on `127.0.0.1` at the port listed in [PORTS.md](PORTS.md). Writeups use `<CHALLENGE_HOST>` for the server address, so replace it with `127.0.0.1`. A few challenges relied on outside services or on-site hardware during the event, so they can't be fully replayed.

## Challenge Listing

### Finals

#### Crypto

- [Advent Calendar](./crypto/advent-calendar/README.md) ([Solution](./crypto/advent-calendar/sol/README.md)) (medium)
- [Blitzbook](./crypto/blitzbook/README.md) ([Solution](./crypto/blitzbook/sol/README.md)) (medium)
- [Pay to Win?](./crypto/pay-to-win/README.md) ([Solution](./crypto/pay-to-win/sol/README.md)) (medium)
- [Print Spooler](./crypto/print-spooler/README.md) ([Solution](./crypto/print-spooler/sol/README.md)) (easy)
- [Save Scum](./crypto/save-scum/README.md) ([Solution](./crypto/save-scum/sol/README.md)) (easy)
- [Tessera](./crypto/tessera/README.md) ([Solution](./crypto/tessera/sol/README.md)) (easy)

#### Forensics

- [Free RAM Cleaner](./forensics/free-ram-cleaner/README.md) ([Solution](./forensics/free-ram-cleaner/sol/README.md)) (medium)
- [Patch Notes](./forensics/patch-notes/README.md) ([Solution](./forensics/patch-notes/sol/README.md)) (medium)
- [Unsaved Changes](./forensics/unsaved-changes/README.md) ([Solution](./forensics/unsaved-changes/sol/README.md)) (easy)
- [Shift Change](./forensics/shift-change/README.md) ([Solution](./forensics/shift-change/sol/README.md)) (medium)
- [password-reuse](./forensics/password-reuse/README.md) ([Solution](./forensics/password-reuse/sol/README.md)) (hard)

#### Misc

- [API-APT 2](./misc/api-apt-root/README.md) ([Solution](./misc/api-apt-root/sol/README.md)) (easy)
- [blitzLMS 2](./misc/blitzlms-2/README.md) ([Solution](./misc/blitzlms-2/sol/README.md)) (medium)
- [Commando Gold](./misc/commando-gold/README.md) ([Solution](./misc/commando-gold/sol/README.md)) (easy)
- [Role Play](./misc/role-play/README.md) ([Solution](./misc/role-play/sol/README.md)) (medium)

#### Pwn

- [amazon-warehouse](./pwn/amazon/README.md) ([Solution](./pwn/amazon/sol/README.md)) (hard)
- [baby-shellcode](./pwn/baby-shellcode/README.md) ([Solution](./pwn/baby-shellcode/sol/README.md)) (easy)
- [relationship-of-command](./pwn/relationship-of-command/README.md) ([Solution](./pwn/relationship-of-command/sol/README.md)) (hard)

#### OSINT

- [Quantum Radio Code](./osint/quantum-radio-code/README.md) ([Solution](./osint/quantum-radio-code/sol/README.md)) (medium)
- [tessera-hq/docs](./osint/tessera-hq-docs/README.md) ([Solution](./osint/tessera-hq-docs/sol/README.md)) (medium)

#### Reverse Engineering

- [Please mind the platform gap.](./rev/mind-the-gap/README.md) ([Solution](./rev/mind-the-gap/sol/README.md)) (easy)
- [pandora's box](./rev/pandoras-box/README.md) ([Solution](./rev/pandoras-box/sol/README.md)) (medium)

#### Web

- [API-APT](./web/api-apt/README.md) ([Solution](./web/api-apt/sol/README.md)) (hard)
- [blitzLMS](./web/blitzlms/README.md) ([Solution](./web/blitzlms/sol/README.md)) (medium)
- [Firmware Mirror](./web/firmware-mirror/README.md) ([Solution](./web/firmware-mirror/sol/README.md)) (easy)
- [Folio](./web/folio/README.md) ([Solution](./web/folio/sol/README.md)) (hard)
- [TF-RCEaaS](./web/tfaas/README.md) ([Solution](./web/tfaas/sol/README.md)) (hard)

### Qualifiers

#### Crypto

- [Off by One](./crypto/off-by-one/README.md) ([Solution](./crypto/off-by-one/sol/README.md))
- [Orchid Has Two Shadows](./crypto/orchid-has-two-shadows/README.md) ([Solution](./crypto/orchid-has-two-shadows/sol/README.md))
- [Same Kopi, Different Cup](./crypto/same-kopi-different-cup/README.md) ([Solution](./crypto/same-kopi-different-cup/sol/README.md))
- [Scytale](./crypto/scytale/README.md) ([Solution](./crypto/scytale/sol/README.md))
- [Singlish as a Service](./crypto/singlish-as-a-service/README.md) ([Solution](./crypto/singlish-as-a-service/sol/README.md))
- [The Rain Has a Public Key](./crypto/rain-has-a-public-key/README.md) ([Solution](./crypto/rain-has-a-public-key/sol/README.md))

#### Forensics

- [94 Seconds Earlier](./forensics/94-seconds-earlier/README.md) ([Solution](./forensics/94-seconds-earlier/sol/README.md))
- [One More Commit Before Kopitiam](./forensics/one-more-commit-before-kopitiam/README.md) ([Solution](./forensics/one-more-commit-before-kopitiam/sol/README.md))
- [Packet Kueh](./forensics/packet-kueh/README.md) ([Solution](./forensics/packet-kueh/sol/README.md))
- [Receipt Printer Astrology](./forensics/receipt-printer-astrology/README.md) ([Solution](./forensics/receipt-printer-astrology/sol/README.md))
- [Roam Logs](./forensics/roam-logs/README.md) ([Solution](./forensics/roam-logs/sol/README.md))
- [Soundcheck at 1:59](./forensics/soundcheck-at-159/README.md) ([Solution](./forensics/soundcheck-at-159/sol/README.md))
- [The Packet That Took the Stairs](./forensics/packet-that-took-the-stairs/README.md) ([Solution](./forensics/packet-that-took-the-stairs/sol/README.md))

#### Misc

- [A Recording from Space](./misc/space-recording/README.md) ([Solution](./misc/space-recording/sol/README.md))
- [Needle in a Directory](./misc/needle-in-a-directory/README.md) ([Solution](./misc/needle-in-a-directory/sol/README.md))
- [ragebait](./misc/ragebait/README.md) ([Solution](./misc/ragebait/sol/README.md))
- [Unreliable Narrator](./misc/unreliable-narrator/README.md) ([Solution](./misc/unreliable-narrator/sol/README.md))
- [Unreliable Narrator: The Collector's Edition](./misc/unreliable-narrator-part-2/README.md) ([Solution](./misc/unreliable-narrator-part-2/sol/README.md))
- [Whack-a-Mole](./misc/whackamole/README.md) ([Solution](./misc/whackamole/sol/README.md))

#### OSINT

- [Certified Leak](./osint/certified-leak/README.md) ([Solution](./osint/certified-leak/sol/README.md))
- [Follow the Roam](./osint/follow-the-roam/README.md) ([Solution](./osint/follow-the-roam/sol/README.md))
- [Ghost Rider](./osint/ghost-rider/README.md) ([Solution](./osint/ghost-rider/sol/README.md))

#### Pwn

- [Heap Karaoke 2AM](./pwn/heap-karaoke-2am/README.md) ([Solution](./pwn/heap-karaoke-2am/sol/README.md))
- [Lean Proofs](./pwn/lean-proofs/README.md) ([Solution](./pwn/lean-proofs/sol/README.md))
- [Mic Check, One, Two, Free](./pwn/mic-check-one-two-free/README.md) ([Solution](./pwn/mic-check-one-two-free/sol/README.md))
- [Prims](./pwn/prims/README.md) ([Solution](./pwn/prims/sol/README.md))
- [Prims Revenge](./pwn/prims-revenge/README.md) ([Solution](./pwn/prims-revenge/sol/README.md))
- [ROP2Impress](./pwn/rop2impress/README.md) ([Solution](./pwn/rop2impress/sol/README.md))

#### Reverse Engineering

- [fraude-code](./rev/fraude-code/README.md)
- [Eight Registers, No Compiler](./rev/eight-registers-no-compiler/README.md) ([Solution](./rev/eight-registers-no-compiler/sol/README.md))
- [Infinite GPA Hack](./rev/infinite-gpa-hack/README.md) ([Solution](./rev/infinite-gpa-hack/sol/README.md))
- [Snake](./rev/snake/README.md) ([Solution](./rev/snake/sol/README.md))
- [The Lift Only Goes Sideways](./rev/lift-only-goes-sideways/README.md) ([Solution](./rev/lift-only-goes-sideways/sol/README.md))

#### Web

- [Berth Control](./web/berth-control/README.md) ([Solution](./web/berth-control/sol/README.md))
- [Container Says This Side Up](./web/container-says-this-side-up/README.md) ([Solution](./web/container-says-this-side-up/sol/README.md))
- [Gate Zero](./web/gate-zero/README.md) ([Solution](./web/gate-zero/sol/README.md))
- [No Humans Were Logged In](./web/no-humans-were-logged-in/README.md) ([Solution](./web/no-humans-were-logged-in/sol/README.md))
- [Parcel 404](./web/parcel-404/README.md) ([Solution](./web/parcel-404/sol/README.md))
- [Port Authority](./web/port-authority/README.md) ([Solution](./web/port-authority/sol/README.md))
- [The Queue Is a Mobius Strip](./web/queue-is-a-mobius-strip/README.md) ([Solution](./web/queue-is-a-mobius-strip/sol/README.md))

## Writing a Challenge

See [CONTRIBUTING.md](CONTRIBUTING.md) for scoring values and the standard layout of `challenge.yml`, READMEs, writeups, Dockerfiles and Compose files. Host ports are allocated in [PORTS.md](PORTS.md).
