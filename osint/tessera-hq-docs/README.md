# tessera-hq/docs

A finals OSINT challenge, played entirely online, set at the same startup as [Tessera](../../crypto/tessera/README.md). Tessera's docs site links to its source on GitCafe, which has three weeks of history from three people and dependabot. The repo's `main` is clean because every PR was squash-merged, but merged branches were never deleted, and the intern's `jules/b2-worker` branch still has a commit that added `.dev.vars` with a Backblaze B2 key. The key was never rotated. It is read-only, but besides the docs bucket it also covers a backups bucket where the founder "removed" the seed round data room by hiding it. B2 keeps the earlier version, and that version holds the flag.

## Challenge Description

- Category: OSINT
- Difficulty: Medium
- Author: @commit2main
- Files: None. Players start from the docs site.

> gm. docs are live. 📚
>
> we shipped a full docs site in one sprint because we only hire cracked engineers (and one intern who's learning fast 🙏). it's served from our own storage at the edge, so it loads faster than your entire stack.
>
> NOTE: You do not need to know Tessera (Crypto) to solve the challenge, and it does not provide helpful information for that challenge!
>
> `https://tessera-docs.sit-cyberh4ts.workers.dev`

## How It Works

The docs site is a VitePress build served by a Cloudflare Worker (`src/docs/src/worker.js`) out of a private B2 bucket, `tessera-docs-site`. The Worker authenticates with the same read-only key that leaked, and refuses any path that could reach outside the site bucket. Every documentation page (all but the landing page) has an "Edit this page on GitCafe" link to `git.cafe/tessera-hq/docs`.

The GitCafe repo is built locally by `src/setup/build_repo.py` with forged commit dates, then pushed. In-world it moved from GitHub, so the PRs only exist as `(#n)` squash commits on `main`, and each one lists its branch commits in the message. The squash commit for #3 lists "remove .dev.vars", and the branch it came from, `jules/b2-worker`, is still there with the commit that added the key.

The key has `listBuckets`, `listFiles` and `readFiles`, restricted to two buckets (a B2 multi-bucket key): the site bucket and `tessera-backups`. Both names show in the key's permissions (`b2 account get`). Nothing else in the B2 account is reachable with it. The ops log in `tessera-backups` says the seed round data room was hidden. B2's hide only adds a marker version, so the earlier upload of `exports/seed-dataroom.md` still downloads by file ID.

The key is shared by every team and is read-only, so nobody can delete the flag or host files in the bucket. The docs pages describe Tessera only at marketing level and say nothing about how its handshake works, so they don't help with the crypto challenge.

## Intended Solve

1. Open any documentation page, such as Quickstart, and follow its "Edit this page on GitCafe" link to the repo.
2. Notice the worker reads B2 credentials from `.dev.vars`, and that squash commit #3 lists "remove .dev.vars".
3. Open the kept branch `jules/b2-worker` and read `.dev.vars` in the commit "wrangler scripts and local dev config".
4. Authorise the B2 CLI with the key, read the bucket names from `b2 account get`, and list `tessera-backups` with `--versions`.
5. Download the hidden data room's earlier version by file ID and read the flag.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/docs/`: the Tessera docs repo as it ends up on `main`: VitePress pages in `docs/`, the Worker that serves the build from B2 (`src/worker.js`, `wrangler.jsonc`) and `package.json`.
- `src/setup/build_repo.py`: builds the whole GitCafe repo locally with forged dates: 11 PRs as squash commits (two never merged), a few commits per PR branch, direct pushes to main, every branch kept.
- `src/setup/setup.py`: creates the B2 buckets, files, hidden version and read-only key, and checks them (`uv run`, uses `b2sdk`).
- `src/setup/backups/`: what goes into the backups bucket. `{D-n}` and `{NIGHT}` become dates relative to the day `backups` runs.
- `sol/solve.py`: the solver for the B2 half.
- `sol/evidence/`: screenshots of the live docs site and GitCafe repo used in the writeup.

## Deployment

Do it all on the same day, ideally the day before the event: every forged date is relative to the day each script runs. The key has to exist before the repo is built, and the docs build before the site upload. Run every block below from this challenge folder, `osint/tessera-hq-docs`.

### 1. Backblaze B2

The account can hold other buckets: `setup.py key` restricts the leaked key to the two challenge buckets, and `check` confirms it. Add a card, and set daily caps under **Caps & Alerts** (a few dollars is plenty). Without a card the free daily transaction caps apply, and a team scripting against the key could use them up mid-event. Then make an admin key (**App Keys**, all buckets, read and write) for the setup script.

```sh
(cd src/docs && bun install --no-save && bun run docs:build)
export B2_ADMIN_KEY_ID=... B2_ADMIN_KEY=...
(cd src/setup && uv run setup.py buckets)
(cd src/setup && uv run setup.py site)
(cd src/setup && uv run setup.py backups)   # only runs on an empty bucket
(cd src/setup && uv run setup.py key)       # prints the leaked key once: keep it for steps 2 to 4
```

B2 bucket names are global. If `tessera-docs-site` is taken, change `B2_BUCKET` in `src/docs/wrangler.jsonc` (`setup.py` reads it from there) and the sync target in `src/docs/package.json`. If `tessera-backups` is taken, change `BACKUP_BUCKET` in `setup.py`. The in-world text files mention both names too.

B2 stamps every upload with the real time, so `b2 ls -l` shows the moment `site` and `backups` ran. The scripts put the story's time in each file's `src_last_modified_millis` instead, which is the "modified" time `rclone`, Cyberduck and `b2 file info` show, and the dates written inside the backup files are relative to the setup day. The ops log's last line, the hide, is dated today, which matches the hide marker's real time.

### 2. The Worker

```sh
cd src/docs
bunx wrangler deploy
bunx wrangler secret put B2_KEY_ID      # the key from `setup.py key`
bunx wrangler secret put B2_APP_KEY
cd ../..
```

This serves the site at `https://tessera-docs.<account>.workers.dev`. Add a route or custom domain if you want a nicer URL. The URL is the last paragraph of the `challenge.yml` description (currently `https://tessera-docs.sit-cyberh4ts.workers.dev`), so update it there and in this README's copy of the description.

### 3. GitCafe

1. Create the organisation `tessera-hq` and an empty public repo `docs`. If the name is taken, change the edit link in `src/docs/docs/.vitepress/config.mjs` and rebuild and re-upload the site. Don't name a GitHub organisation anywhere: `github.com/tessera-hq` belongs to someone else.
2. In the repo's **Settings → General**, make sure **Automatically delete head branches** is off.
3. Build the repo locally and push every branch. Don't open PRs on GitCafe: GitCafe would stamp them with today's date. In-world the repo moved from GitHub, so the PRs only exist as `(#n)` squash commits.

```sh
export B2_KEY_ID=... B2_APP_KEY=...     # the key from `setup.py key`
python src/setup/build_repo.py /tmp/tessera-docs "$B2_KEY_ID" "$B2_APP_KEY"
git -C /tmp/tessera-docs push https://git.cafe/tessera-hq/docs.git --all
```

GitCafe asks for your handle as the username and a **Push code** token as the password. A token made from another template (such as **Org admin**) gets a 403 on push.

Commit emails use `ren@`, `mei@` and `jules@tessera.cyberh4ts.com` (`--email-domain` to change it). Keep it a domain we control: players will pivot on emails, and invented addresses elsewhere could belong to real people.

### 4. Checking before the event

```sh
(cd src/setup && B2_LEAK_KEY_ID=... B2_LEAK_KEY=... DOCS_URL=https://... uv run setup.py check)
```

It confirms the key has exactly `listBuckets, listFiles, readFiles` (so it cannot write), that it sees exactly the two challenge buckets and both are private, that the data room is hidden but its earlier version downloads with the flag from `challenge.yml`, and that the docs site is up. It only reads. Then open the GitCafe repo signed out and confirm the branch list and `jules/b2-worker`'s commits are visible, and that commit dates show the forged history rather than today.

Everything is external (B2, Cloudflare, GitCafe), so check all three on the morning of the event.

### 5. After the event

The leaked key is printed in `sol/README.md` and its screenshots, so revoke it once the event is over. The key shares a B2 account (and its billing and caps) with unrelated buckets.

1. B2 console, **Application Keys**: delete `docs-worker-readonly`. This also takes the docs site down, since the Worker uses the same key.
2. B2 console, **Buckets**: delete `tessera-docs-site` and `tessera-backups` (delete their file versions first).
3. Cloudflare: `bunx wrangler delete` in `src/docs` removes the `tessera-docs` Worker.
4. GitCafe: delete the `tessera-hq/docs` repo (or make it private) and revoke the Push code token.

## Flag Configuration

The flag lives in `challenge.yml` and in `src/setup/backups/exports/seed-dataroom.md`, which `setup.py backups` uploads and then hides. `setup.py check` reads the flag from `challenge.yml` and fails if the hidden version doesn't contain it. Changing the flag after setup means uploading a new version of the data room and hiding it again by hand.
