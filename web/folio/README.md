# Folio

Folio is a creator-profile platform where each account customises its public page. Reported profiles are reviewed by staff in a privileged browser that renders review-only metadata — including a review signature — that ordinary visitors never receive.

## Challenge Description

- Category: Web
- Difficulty: Hard
- Author: Anonymous
- Files: None (the challenge is hosted by the organizers; nothing in `distrib/` is handed out)

> Folio is a creator-profile platform. Every team gets an isolated workspace and can customise their profile's branding. Staff review reported profiles in a privileged browser that renders review-only metadata the public page never shows. Recover the review signature.
>
> For a team, share one account: separate registrations intentionally create separate isolated workspaces.
>
> `http://45.77.247.35:22019`
>
> `http://5.223.64.53:22019`

## How It Works

`src/app.py` is a Flask app. The **Profile backdrop** field on Settings → Appearance is checked only for length (`MAX_BACKDROP_LENGTH`, 4500 characters by default) and for `<`/`>`, then emitted unescaped into the profile's generated theme rule (`--folio-backdrop:{{ profile_backdrop | safe }};`), so it can close the rule and append arbitrary CSS.

When a profile is reported, a headless Chromium review worker logs in as staff and renders it with the creator's branding. Only in that staff view does the profile card carry `data-review-state="manual" data-verification="<FLAG>"`. The CSP (`script-src 'none'`, `img-src 'self' data:`) rules out script and external exfiltration, but Insights documents a per-account same-origin campaign pixel, `/media/pixel/<pixel_key>/<tag>.gif`, and lists the latest 100 tags requested. Injected CSS that requests a pixel only when a selector on `data-verification` matches is a blind oracle on the flag.

## Intended Solve

1. Register one account, find its pixel key on Insights, and confirm the backdrop field injects CSS into the public profile.
2. Inject rules of the form `body:has(.profile-card[data-verification*="X"]) <box>:before{content:url(/media/pixel/KEY/present-X.gif)}`, each on a different element/pseudo-element box so they don't override each other, and report the profile to learn which characters the flag contains.
3. For each position, inject one `^=` prefix rule per present character, report, and read which tag fired in Insights; repeat until the closing `}`.

`sol/solve.py` automates the whole loop.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/app.py`: the Flask app, the review queue and the Chromium review workers
- `src/templates/`, `src/static/app.css`: the page templates and stylesheet
- `src/entrypoint.sh`: prepares the SQLite data volume as root, then starts Waitress as `ctf`
- `src/requirements.txt`: pinned Python dependencies
- `src/Dockerfile`: the production image
- `biome.json`: keeps Biome off the Jinja templates
- `sol/solve.py`: the solver
- `sol/README.md`, `sol/images/`: the writeup and its screenshots

## Deployment

```sh
docker compose up --build --wait
python3 sol/solve.py http://127.0.0.1:22019 --timeout 45 --review-attempts 3
```

The health check at `http://127.0.0.1:22019/healthz` includes `review_queue` and `review_workers`, useful during a busy event.

One stateless instance is shared by all teams:

- Player-created profiles are isolated by a random internal workspace ID, excluded from Discover, and return a normal 404 to other teams guessing a private profile URL. The staff account can still render any workspace, so review works for everyone.
- The campaign pixel is account-specific via a high-entropy `pixel_key`, and Insights only queries the logged-in account's key, so one team cannot read another team's callback tags.
- Reports run through a bounded FIFO queue served by several headless Chromium review workers (`BOT_WORKERS`, default 4), so a burst of reports is queued rather than dropped.

Give each team **one** login: registering a second account intentionally creates a separate isolated workspace.

The app is served by Waitress in one process (which owns the review queue and the Chromium workers). Waitress buffers request headers in its async loop and only hands complete requests to its thread pool, so idle or slow-trickling clients hold a socket, not a worker thread; open connections are capped at 4000 (Compose raises `nofile` to 8192). Tune `BOT_WORKERS`, `REVIEW_QUEUE_SIZE`, `BOT_DWELL_SECONDS` and `WAITRESS_THREADS` to the host.

### Troubleshooting

```sh
docker compose logs --tail=200 chall
```

The app logs queue depth, review-worker activity and Chromium failures.

## Flag Configuration

The flag is the staff **review signature**. It is set in `compose.yaml` (`FLAG`); keep it in sync with `challenge.yml`.
