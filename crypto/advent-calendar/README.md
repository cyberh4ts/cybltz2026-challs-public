# Advent Calendar

An advent calendar that needs no server: each of its 24 doors is a Rivest-Shamir-Wagner time-lock puzzle, and all of them share one RSA modulus n. Door d opens with `W(d·t) = 2^(2^(d·t)) mod n`, so each door sits t = 2^40 squarings after the one before, which is about a day on an FPGA. The workshop knows the factors of n and posts each door's answer once its date arrives (5 December, so doors 1–5).

The elves sealed every door with Ron Rivest's LCS35 puzzle generator, which appends `(seed value b for p = …)` to the secret so that whoever checks a solution can factor n. That is fine for one puzzle. Here 24 puzzles share n, so opening door 1 hands players p, then φ(n), and door 24's answer becomes a single modular exponentiation.

## Challenge Description

- Category: Crypto
- Difficulty: Medium
- Author: @unablebagel
- Files: None (players use the live calendar)

> Santa's workshop has upgraded its security system. Apparently, even elves can't be trusted these days.
>
> You've stumbled upon a precious advent vault. MY PRECIOUS!!! However, the history of advent calendars has made it very clear that you are only supposed to open one door each day, and every door here is sealed with a time-lock puzzle that takes years of compute to open early.
>
> One does not simply wait for Christmas. Find a way to bypass the time-lock and unlock Door 24 before its rightful day arrives.
>
> `http://<CHALLENGE_HOST>:22025`

## How It Works

- `/api/calendar` returns n (hex), t, and each door's `z` (hex), where `z = secret XOR W(d·t)` and the secret is read as a big-endian integer, as in LCS35.
- `/api/key/<d>` returns `W(d·t)` in hex for doors up to the pinned date and `403` after it.
- A door's secret is `title\nicon\nbody (seed value b for p = …)`. Every secret must be smaller than n, so the app refuses to start if a door's text is too long.
- The page explains the scheme and shows n and t, so the construction is public. The bug is the seed line, not anything hidden. The page never names LCS35, but it leaves a trail for players new to cryptography: the notes say the factors of n let the workshop skip the squaring, and door 3 retells Rivest's 1999 MIT puzzle and quotes its real plaintext, `!!! Happy Birthday LCS !!!`, so door 3's own secret reads exactly like LCS35's, seed line and all. Searching the seed line, or "Happy Birthday LCS", leads to Rivest's description.

## Intended Solve

1. Read "How the doors work": door 24 is 19·2^40 squarings past door 5, which is out of reach.
2. Open door 1. Its secret ends with `(seed value b for p = …)`.
3. Search the seed line (or door 3's "Happy Birthday LCS"). It is Rivest's LCS35 format: "a seed value b, such that 5^b (mod 2^1024) is just below a prime factor of n". Then `p = nextprime(5^b mod 2^1024)`, `q = n / p`, and φ(n) = (p−1)(q−1).
4. Compute `W(24t) = 2^(2^(24t) mod φ(n)) mod n` and XOR it with door 24's `z`.

`sol/solve.py` does this with the Python standard library in under a second.

Full writeup: [sol/README.md](sol/README.md).

## Prior Art

- [LCS35 puzzle description and generator source](https://people.csail.mit.edu/rivest/pubs/Riv99b.lcs35-puzzle-description.txt) (Rivest, 1999). The seed line format and `p = nextprime(5^b mod 2^1024)` come straight from it.
- Rivest, Shamir and Wagner, "Time-lock puzzles and timed-release crypto" (1996).
- LCS35 was solved in 2019 by Bernard Fabrot on a home PC, with the Cryptophage FPGA team close behind. Cryptophage's rate, LCS35's 7.97×10^13 squarings in about two months, is where t = 2^40 per door comes from.
- Real time-lock and delay schemes stand or fall on nobody knowing the group order. That is why Ethereum's planned VDF needed an RSA setup ceremony (and why [ZenGo's DogByte attack](https://zengo.com/dogbyte-attack-playing-red-team-for-eth2-0-vdf) on that ceremony mattered), and why Chia uses class groups.

## Layout

- `src/app.py`: the API and the calendar's door schedule
- `src/timelock.py`: LCS35-style prime generation and sealing
- `src/doors.py`: the text behind each door (door 24 holds the flag)
- `src/static/`: the calendar page, which decrypts doors with BigInt XOR. The headings and door numbers use Young Serif (SIL Open Font License, `fonts/OFL.txt`), self-hosted so the page needs no outside network
- `sol/solve.py`: the solver

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py http://127.0.0.1:22025
```

One stateless instance is shared by all teams. The service is a Flask app served by Waitress, and the doors are sealed in memory at startup (well under a second), so the container runs read-only with no volume.

| Variable                         | Purpose                                                                                                                                                                                |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `FLAG`                           | Placed behind door 24. Keep it in sync with `challenge.yml`.                                                                                                                           |
| `CALENDAR_TODAY`                 | The date the calendar believes it is (default `2026-12-05`). It is pinned rather than read from the clock so the server's timezone and midnight don't matter.                          |
| `PUZZLE_P_SEED`, `PUZZLE_Q_SEED` | Rivest's seeds for p and q. They fix n, and with it every door, across restarts and between the two hosts. If unset, random seeds are drawn at boot. `PUZZLE_Q_SEED` must stay secret. |

The app refuses to start unless `CALENDAR_TODAY` falls between 1 and 23 December, so door 1 is open and door 24 stays shut. After deploying, check that `/api/key/6` returns `403` and that `sol/solve.py` prints the flag.

## Flag Configuration

The flag lives in two places: the `FLAG` environment variable in `compose.yaml` (the app places it behind door 24) and `flags` in `challenge.yml`. Change both to rotate it.
