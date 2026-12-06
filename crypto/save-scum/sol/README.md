# Save Scum Writeup

## Overview

The challenge is an idle mining game, Deep Dig. You earn coins while the page is open, and the shop sells the flag (the "Mother Lode") for 1,000,000,000 coins. You can keep buying equipment to earn faster, but each piece costs 15% more than the last, and earnings stop after an hour away. Even perfect play for the whole 8-hour CTF ends around 4 million coins.

![The game: a cross-section of the mine with the Mother Lode at the bottom, the coin count, four pieces of equipment, and a Save menu in the corner](evidence/game.png)

The **Save** menu in the corner lets you download your progress as `deepdig.sav` and load a save file back. If we can edit that file, we can give ourselves the coins.

## Reading the page

The game is three small files: `index.html`, `game.js` and `game.css`. `game.js` has a note on what a save file is:

```js
// .sav = 16-byte nonce + AES-256-CTR ciphertext (base64 over the API)
```

Open DevTools and watch the network tab. Every few seconds the page sends its save to `/api/haul`, and every response looks like this:

```json
{
	"save": "vKQ7VgLYVqFuo2DM4RLQNLbKgHLwDuG+Wqpw85EJ2h1b93ayTqZBYSrE53sHFlnJKaO/oFMnNPLwwKhc9UZsh1HMjpZO2uzAO7i1EO7j",
	"state": {
		"name": "guest-783780",
		"coins": 4,
		"last": 1796215610,
		"owned": {}
	},
	"rate": 1,
	"prices": {
		"copper-pick": 15,
		"steam-drill": 200,
		"mine-cart": 3000,
		"dynamite": 40000
	}
}
```

So the server keeps nothing. The save _is_ the game: the page sends it with every action, the server decrypts it, updates it and sends back a new one. `state` is the decrypted save, which the page uses to draw the screen.

Download the save file and compare it with `state`:

```python
>>> import json
>>> raw = open("deepdig.sav", "rb").read()
>>> len(raw), len(json.dumps(state, separators=(",", ":")))
(78, 62)
```

78 = 16 + 62: the 16-byte nonce, then one ciphertext byte per character of `state` written as compact JSON. (Download the file right after a response, or take `save` from that response and base64-decode it, so the file and `state` belong together. The page collects every 10 seconds and each new save has a new nonce.)

## Why CTR is the problem

CTR mode turns AES into a stream cipher. AES encrypts the nonce and a counter to produce a stream of random-looking bytes, the keystream, and the save is XORed with it byte by byte:

```text
ciphertext = plaintext ⊕ keystream
```

XOR undoes itself, so if you know the plaintext and the ciphertext you know the keystream:

```text
keystream = ciphertext ⊕ plaintext
```

We know both: the ciphertext is in the save file and the plaintext is in `state`. With the keystream we can encrypt any plaintext we like, and the server will decrypt it under the same nonce (which sits in the save, so we just keep it). Nothing checks that the ciphertext is one the server made. That check would need a MAC, or an authenticated mode like AES-GCM.

A fresh nonce on every save doesn't help here. It stops one save's keystream decrypting another (keystream reuse), but this attack reuses the nonce that's already in the save, and the server accepts it.

## The catch: the save can't get longer

The obvious edit is `"coins":4` → `"coins":9999999999`. Try it and the game says `corrupted save`.

We only know the keystream for the 62 bytes the save already has. Byte 63 onwards would be decrypted with keystream we've never seen, so it comes out as garbage and the JSON breaks. A forged save can be **at most as long as the original**. Shorter is fine, since we just cut the ciphertext.

`"coins":4` has 1 digit and the flag needs 10. Take the room from the name:

```text
old: {"name":"guest-783780","coins":4,"last":1796215610,"owned":{}}
new: {"name":"g","coins":9999999999,"last":1796215610,"owned":{}}
```

The name loses 11 characters and the coins gain 9, so the new save is 2 bytes shorter.

(Any longer save would work too. Saves grow as you play and buy equipment, and each one gives you keystream for its own length under its own nonce.)

## Forging the save

```python
nonce, ct = raw[:16], raw[16:]
old = json.dumps(state, separators=(",", ":")).encode()
new = json.dumps(
    {**state, "name": "g", "coins": 9999999999}, separators=(",", ":")
).encode()

keystream = bytes(c ^ p for c, p in zip(ct, old))
forged = nonce + bytes(k ^ p for k, p in zip(keystream, new))
open("forged.sav", "wb").write(forged)
```

Open the **Save** menu, click **Load save file** and pick `forged.sav`. The server decrypts it to our JSON, the counter jumps to 9,999,999,999, and buying the Mother Lode shows the flag:

![The forged save loaded with miner "g" and about 9 billion coins left after buying, the shaft dug all the way down, and the flag dialog](evidence/flag.png)

## Flag

```text
CYBLTZ2026{ch34t_eng1ne_j4ckp0t}
```

## Why there's no shortcut

- **Playing honestly:** equipment prices grow faster than the earnings they add, so perfect play over 8 hours ends around 4 million coins. Even the best end-game rate, about 5,800 coins a second, held for all 8 hours would be under 170 million. Clicking or scripting doesn't help, because coins depend only on time, measured by the server's clock.
- **Save scumming:** loading an old save works, but there's no randomness to reroll, so it doesn't earn anything.
- **The page's JavaScript** only displays what the server returns. Prices and the coin check are on the server.

The lesson: encryption keeps data secret, not unchanged. Anything a client hands back to you needs an integrity check. Use authenticated encryption (AES-GCM, ChaCha20-Poly1305) or add an HMAC, and a tampered save is rejected.

## Solve Script

`sol/solve.py` starts a new game, forges the save as above, loads it and buys the flag. It needs only the Python standard library.

```sh
python sol/solve.py http://<CHALLENGE_HOST>:22023
```
