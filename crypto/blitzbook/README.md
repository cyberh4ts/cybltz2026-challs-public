# Blitzbook

A crypto/web challenge. "Blitzbook" only hosts an HTML page you upload if it comes with a valid ECDSA signature over the exact HTML, checked against a fixed P-256 public key. The signing key is weak — its private scalar is tiny — so you can recover it, sign anything, and reach the Jinja2 template injection behind the upload gate.

## Challenge Description

- Category: Crypto
- Difficulty: Medium
- Author: @cane
- Files: `distrib/blitzbook.zip` (the app source `app.py`, `index.html`, `Dockerfile`, `static/`, the public key, and a placeholder `flag.txt` — enough to find the weak key and the injection offline; its `Dockerfile` is a simplified one for player reference and does not match production)

> Join my secure social media site!
>
> `http://<CHALLENGE_HOST>:22030`

## How It Works

- `GET /public_key.pem` hands out the P-256 public key.
- `POST /submit` takes an `html` field and a `signature` file. It verifies the signature (DER or raw `r||s`) over the submitted HTML with ECDSA/SHA-256; only a valid signature gets the page saved and a one-time view link.
- `GET /hosted-pages/<name>` renders the saved page with `render_template` — i.e. as a Jinja2 template — then deletes it. Anything you can upload is server-side template injection.

The gate is the signature. The private key's scalar `d` is tiny (`d = 67`), so `d * G == Q` falls out of a short brute-force loop. The flag name — "2 to the power of two bits of entropy" — is the hint that the keyspace is trivially small.

## Intended Solve

1. Fetch the public key and brute-force the small private scalar `d`.
2. Sign a Jinja2 SSTI payload that reads the flag, e.g. `{{ cycler.__init__.__globals__.os.popen('cat flag.txt').read() }}`.
3. Upload the payload + signature, then open the one-time hosted page to get the rendered flag.

`sol/solve.py` does this end to end:

```sh
python3 sol/solve.py <CHALLENGE_HOST> 22030
```

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/app.py`, `src/index.html`, `src/static/`: the Flask app and its UI
- `src/requirements.txt`: the pinned Python dependencies the production image installs
- `src/keys/public_key.pem`: the weak P-256 public key (server verifies against it)
- `src/flag.txt`: the real flag (bind-mounted at runtime; keep in sync with `challenge.yml`)
- `sol/solve.py`: the solver
- `distrib/blitzbook.zip`: the player handout

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22030
```

Uploaded pages live on a tmpfs at `/app/hosted-pages`.

## Flag Configuration

The flag lives in `src/flag.txt` (mounted at `/app/flag.txt`) and in `flags` in `challenge.yml`. Change both and restart the container to rotate it. The handout's `flag.txt` is a placeholder and does not need to change.
