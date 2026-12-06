# Whack-a-Mole

## Challenge Description

Category: Misc

Think you’ve got sharp eyes, or are you as blind as a mole?

## Notes for local hosting 

- `docker compose up --build`, then open `http://localhost:22001`.
- The flag is shown on the results screen when a player scores 10 or more out of 12 (`PASS_SCORE` in `src/app.py`). Below that, `/api/submit` returns no score, only the pass mark, so a script cannot change one round at a time and watch the score climb.
- The flag lives in `src/flag.txt` (`CYBLTZ2026{wh4ck3d_th3_4i_3r4s3r}`) and is copied to `/flag.txt` in the container. To change it, edit that file and rebuild.
- The served images in `src/static/img/` and the answers in `src/answers.json`

## Distribution and Deployment

- This is a hosted challenge; `distrib/` is intentionally empty. Do not give players the source, answers, or solution assets.
- Set the public service URL in the CTF platform before publishing. Port 22001 is the local hosting default.
- Use `challenge.yml` for the prompt, flag, scoring, and hint. Keep its flag aligned with `src/flag.txt` if changing it.
- From this directory, run `python sol/solve.py http://localhost:22001` to verify the hosted game returns the flag for the supplied answers.

## Hints

- https://fotoforensics.com/

## Author

@unablebagel
