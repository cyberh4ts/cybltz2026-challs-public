# Public challenge ports

Reserve TCP host ports **22000–22099** repository-wide. Keep valid assignments; allocate an unused port for each new public endpoint and update this reference when changing an allocation. Host ports are fixed in each `compose.yaml`; remap them locally with a Compose override file rather than a port variable.

Bindings use `${CHALLENGE_BIND_IP:-127.0.0.1}` and default to localhost. Set `CHALLENGE_BIND_IP` externally when needed; do not set it in repository `.env` files. This allocation covers TCP only; flag any UDP requirement as unsupported.

**22040–22099** is reserved for per-team challenge instances, which a CTFd plugin starts on demand. Never allocate a challenge a port in that range; fixed allocations use 22000–22039.

| Host port | Challenge path                    | Service | Container port/protocol | Endpoint type |
| --------: | --------------------------------- | ------- | ----------------------- | ------------- |
|     22000 | `crypto/scytale`                  | `chall` | 8080/TCP                | HTTP          |
|     22001 | `misc/whackamole`                 | `chall` | 8080/TCP                | HTTP          |
|     22002 | `pwn/lean-proofs`                 | `chall` | 1337/TCP                | raw TCP       |
|     22003 | `pwn/prims`                       | `chall` | 1337/TCP                | raw TCP       |
|     22004 | `pwn/rop2impress`                 | `chall` | 1337/TCP                | raw TCP       |
|     22005 | `web/parcel-404`                  | `chall` | 5000/TCP                | HTTP          |
|     22006 | `web/gate-zero`                   | `chall` | 8080/TCP                | HTTP          |
|     22008 | `web/queue-is-a-mobius-strip`     | `chall` | 8080/TCP                | HTTP          |
|     22009 | `web/no-humans-were-logged-in`    | `chall` | 8080/TCP                | HTTP          |
|     22010 | `web/container-says-this-side-up` | `chall` | 8080/TCP                | HTTP          |
|     22011 | `web/berth-control`               | `chall` | 8080/TCP                | HTTP          |
|     22012 | `web/port-authority`              | `web`   | 8080/TCP                | HTTP          |
|     22013 | `pwn/mic-check-one-two-free`      | `chall` | 8112/TCP                | raw TCP       |
|     22014 | `pwn/heap-karaoke-2am`            | `chall` | 9002/TCP                | raw TCP       |
|     22019 | `web/folio`                       | `chall` | 5000/TCP                | HTTP          |
|     22020 | `pwn/prims-revenge`               | `chall` | 1337/TCP                | raw TCP       |
|     22021 | `crypto/tessera`                  | `chall` | 8080/TCP                | HTTP          |
|     22022 | `web/firmware-mirror`             | `chall` | 8080/TCP                | HTTP          |
|     22023 | `crypto/save-scum`                | `chall` | 8080/TCP                | HTTP          |
|     22024 | `misc/role-play`                  | `chall` | 8080/TCP                | HTTP          |
|     22025 | `crypto/advent-calendar`          | `chall` | 5000/TCP                | HTTP          |
|     22026 | `pwn/baby-shellcode`              | `chall` | 1337/TCP                | raw TCP       |
|     22027 | `pwn/relationship-of-command`     | `chall` | 1337/TCP                | raw TCP       |
|     22028 | `web/tfaas`                       | `chall` | 5000/TCP                | HTTP          |
|     22029 | `pwn/amazon`                      | `chall` | 1337/TCP                | raw TCP       |
|     22030 | `crypto/blitzbook`                | `chall` | 5000/TCP                | HTTP          |
|     22031 | `web/api-apt`                     | `chall` | 80/TCP                  | HTTP          |
|     22032 | `web/blitzlms`                    | `chall` | 3000/TCP                | HTTP          |
|     22033 | `web/blitzlms`                    | `chall` | 22/TCP                  | SSH           |

`misc/blitzlms-2` has no deployment of its own; it is the root stage of the `web/blitzlms` box and shares both ports above (web `22032`, SSH `22033`).

`misc/ragebait/compose.train.yaml` is for local training/validation. Solver/writeup URL examples are unchanged; use the endpoints above when testing running instances.

Finals challenge descriptions point at the public host `finals.cyberh4ts.com`, not the bind interface, in the format described in [CONTRIBUTING.md](CONTRIBUTING.md#challengeyml). Qualifier challenges (`state: hidden`) keep the addresses they had in the qualifiers. If a host changes, update every `challenge.yml` that names it. Challenge READMEs and writeups use the `<CHALLENGE_HOST>` placeholder. The event's hosts are offline, so run a challenge locally with `docker compose up --build --wait` in its folder and use `127.0.0.1`.
