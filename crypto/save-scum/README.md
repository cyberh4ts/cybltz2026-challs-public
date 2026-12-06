# Save Scum

An idle mining game, Deep Dig, whose shop sells the flag for 1,000,000,000 coins. The server keeps no state: the player's save _is_ the game, encrypted with AES-256-CTR and kept in their browser. CTR mode has no integrity check, so anyone who knows a save's plaintext can rewrite it. The game shows the plaintext in every API response.

## Challenge Description

- Category: Crypto
- Difficulty: Easy
- Author: @commit2main
- Files: None (players use the live game; the server source is not provided)

> i know u guys will probably be a little stressed and frustrated now that u cant use ur favorite AIs to solve the challenges, so i made this little game for u guys, enjoy!!
>
> `http://<CHALLENGE_HOST>:22023`

## How It Works

- A save is `base64(nonce ‖ AES-256-CTR(json))` with a fresh random 16-byte nonce every time the server writes one, so no keystream is ever reused across saves. The key is random per container start and never leaves the server.
- `/api/new` starts a fresh save. `/api/haul` and `/api/buy` take the save, decrypt it and apply the action. All three return `{ save, state, rate, prices }`. `state` is exactly the JSON that was encrypted, so the player always has a known plaintext and ciphertext pair. `/api/collect` is the same as `/api/haul`: it was the original name, but EasyPrivacy (on by default in uBlock Origin, AdBlock Plus and Brave) blocks any request ending in `/api/collect`, which broke the game for players with an ad blocker.
- The Save menu downloads the current save as `deepdig.sav` (the raw nonce and ciphertext bytes) and loads a `.sav` file back through `/api/haul`.
- Coins only come from idle time: the earning rate times the seconds since the save's `last` timestamp, capped at one hour. Equipment can be bought again and again, but each piece costs 15% more than the last of its kind. Simulating a perfect greedy player over the 8-hour CTF ends near 4M coins, and even the best end-game rate (~5,800/s) held for all 8 hours is under 170M, so the flag can't be reached honestly. The numbers live in `src/lib/game.mjs`.
- A save that doesn't decrypt to valid JSON matching the schema (`name`, `coins`, `last`, `owned`, nothing else) is rejected with the same `corrupted save` error, whatever went wrong.

## Intended Solve

1. Read `game.js`: a comment on the save file format says it's AES-256-CTR, a 16-byte nonce then ciphertext. This is the only place the cipher is named.
2. Watch the network tab or download `deepdig.sav`. The ciphertext is exactly as long as the `state` JSON from the same response. Keystream = ciphertext ⊕ plaintext.
3. Write a new JSON with `coins` of at least 1,000,000,000 that is **no longer** than the original, because the keystream is only known for that many bytes. The fresh save's coins are 1 digit, so the extra digits come from shortening the `guest-xxxxxx` name.
4. Encrypt it with the same nonce, write it to a `.sav` file, load it from the Save menu, and buy the Mother Lode.

`sol/solve.py` does this with the standard library.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/server.mjs`: starts the server.
- `src/app.mjs`: the Hono routes.
- `src/lib/save.mjs`: save encryption (AES-256-CTR, no MAC) and the save schema.
- `src/lib/game.mjs`: the game rules: equipment, prices, earnings and buying. `pnpm test` runs `src/lib/game.test.mjs`.
- `src/public/`: the page players see: `index.html`, `game.js` and `game.css`, kept to three readable files because players will read them. `game.js` only renders what the server returns. The cross-section places the player at a depth of log10(coins), with the Mother Lode at 10^9.
- `src/public/fonts/`: Big Shoulders and Big Shoulders Stencil (latin subset, SIL Open Font License, see `OFL.txt`), served locally so the game needs no CDN.
- `sol/solve.py`: the solver.
- `sol/evidence/`: screenshots used in the writeup.

## Deployment

One stateless container.

```sh
docker compose up --build --wait
python3 sol/solve.py http://127.0.0.1:22023
```

The solver prints the plaintext it started from, the forged save as the server decrypted it, and the flag.

Restarting the container makes a new key, so every existing save stops decrypting. The game notices and starts the player on a fresh save, which costs them nothing since honest progress can't reach the flag anyway.

To work on it locally without Docker:

```sh
cd crypto/save-scum/src
pnpm install
FLAG='CYBLTZ2026{test}' PORT=22023 pnpm start
```

## Flag Configuration

Set `FLAG` in `compose.yaml` and update the flag in `challenge.yml` (and the flag in `sol/README.md` and the `sol/evidence/flag.png` screenshot) to match.
