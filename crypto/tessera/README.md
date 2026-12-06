# Tessera

A weekend-vibe-coded "zero-trust identity" startup MVP, pitched as "redefining identity for the agentic era" and launching to a TechCrunch feature tomorrow. Under the branding, nodes authenticate to the controller with a challenge-response handshake modelled on Windows Netlogon, and the credential primitive is AES in CFB8 mode with a fixed all-zero IV — the Zerologon flaw (CVE-2020-1472). The flag (the "deployment manifest") is shown only on the `controller` node's console, which nobody can reach with the real enrolment secret.

## Challenge Description

- Category: Crypto
- Difficulty: Easy
- Author: @commit2main
- Files: None (players interact with the live service and read the client script it serves; the server source is not provided)

> gm. we just shipped the most important primitive in security since TLS. 🚀
>
> Tessera: zero-trust identity for the agentic era. your agents attest to the controller with a challenge-response handshake, so NO secret ever touches the wire. military-grade AES, unbreakable by construction. this is Stripe for trust.
>
> the deployment manifest sits behind the controller console and literally nobody holds the root enrolment secret, not even me. that's not a gap, that's the moat. 😤
>
> we go live tomorrow and the round's already 4x oversubscribed. every solo GP is in my DMs and a16z won't leave the group chat. if you're still rolling your own auth in 2026, idk what to tell you. LFG 🧵
>
> NOTE: You do not need to know tessera-hq/docs (OSINT) to solve the challenge, and it does not provide helpful information for that challenge!
>
> `http://<CHALLENGE_HOST>:22021`

The description is presented as a tech founder's launch-day tweet.

## How It Works

To attest, a node picks an 8-byte challenge, derives a per-handshake session key (`SHA256(shared_secret ‖ client_challenge ‖ server_challenge)`), and encrypts its challenge with AES-CFB8 under that key — using an **all-zero IV**.

CFB8 encrypts one byte at a time: it AES-encrypts the 16-byte feedback register (initially the IV), XORs the top output byte into the plaintext byte, then shifts that ciphertext byte into the register. If the IV is all zeros and the plaintext is all zeros, then whenever the first AES output byte happens to be `0x00` the register stays all zeros and the whole ciphertext comes out zero. That happens for **1 in 256 keys**.

So an attacker sends an all-zero `client_challenge` and an all-zero `client_credential`. The controller mixes a fresh random `server_challenge` into the session key on every handshake, and there is no account lockout, so retrying ~256 times on average lands a session key for which the all-zero credential is correct. Attesting as `controller` sets `is_admin` and the console renders the flag. This is exploit step 1 of the Secura Zerologon whitepaper.

## Intended Solve

1. Read the attest page's client script (`/static/auth.js`, served unminified). It shows the whole protocol: the node chooses its own challenge, the IV is a constant 16 zero bytes, and CFB8 is hand-built over single-block AES.
2. Recognise the all-zero CFB8 / zero-IV property (or recognise the Netlogon-style machine handshake → Zerologon).
3. Script the handshake against the HTTP API: request a challenge for `controller`, POST an all-zero challenge + all-zero credential, retry until attested, then read `/dashboard`.

`sol/solve.py` does exactly this with the standard library only.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Stylesheet

`src/static/app.css` is a committed build artifact, so neither the runtime nor a deploy needs Node. Only rebuild it after changing the markup. The challenge keeps no Node project: `build-css.sh` installs Tailwind and Basecoat in a throwaway temp directory and compiles against the templates. It needs [bun](https://bun.sh):

```sh
cd crypto/tessera
./build-css.sh
```

## Layout

- `src/app.py`: Flask app — enrolment, the `/api/challenge` and `/api/auth` handshake, and the controller-gated console.
- `src/crypto.py`: the credential primitive (AES-CFB8, zero IV).
- `src/static/auth.js`: the client handshake, kept readable on purpose. It uses SHA-256 from `js-sha256` and single-block AES from `aes-js` (vendored under `src/static/vendor/`) rather than WebCrypto, so the in-browser attest flow works on plain HTTP, not only in a WebCrypto secure context (HTTPS or localhost).
- `src/static/app.css`: compiled stylesheet — Tailwind CSS utilities plus the [Basecoat UI](https://basecoatui.com) (v1.3.0) component system. Committed so the runtime image needs no Node build and there is no CDN dependency.
- `build-css.sh`: regenerates `src/static/app.css` (see Rebuilding the Stylesheet).
- `src/templates/`: the pages (styled with Tailwind utilities and Basecoat component classes).
- `sol/solve.py`: the solver (standard library, one loop).
- `tests/test_crypto.py`: unit tests for the primitive and the 1/256 property.

## Deployment

One stateless container.

```sh
docker compose up --build --wait
python3 sol/solve.py http://127.0.0.1:22021
```

The solver prints the flag on success. Expect it to take anywhere from a handful to a couple of thousand handshakes — the attack is probabilistic (mean ~256).

The container holds no persistent state: the node database lives in a tmpfs and the `controller` account is reseeded on every start. Gunicorn runs with `--preload`, so the app imports once in the master (seeding the database and, unless set in the environment, generating `SECRET_KEY` and the controller's `ADMIN_PASSWORD`) before forking workers that share those values. Neither the cookie signing key nor the controller secret is committed anywhere.

## Flag Configuration

Set `FLAG` in `compose.yaml` and update the flag in `challenge.yml` to match. The flag is only ever rendered on the console to the `controller` session, which requires a successful `controller` handshake.
