# tessera-hq/docs Writeup

## Overview

The founder is bragging about a docs site built in one sprint (partly by an intern) and served from their own storage. Docs sites link to their source, and a rushed repo is a good place for a secret to slip in. Squash merges hide a branch's own commits from `main` without deleting them, and the docs FAQ boasts that nothing ever needs rotating, so a leaked key would still work. The job is to find where a key survived and what it opens.

## The docs

The docs site, `https://tessera-docs.sit-cyberh4ts.workers.dev`, is a VitePress site for Tessera. The landing page links to the Quickstart and Concepts pages. The content is marketing, but every documentation page ends with **Edit this page on GitCafe**:

![The bottom of the Quickstart page: a tip box, the "Edit this page on GitCafe" link and a "Next page: Concepts" button](evidence/01-docs-edit-link.png)

The link points at `https://git.cafe/tessera-hq/docs/blob/main/docs/quickstart.md`, so the source lives in the repo `tessera-hq/docs`.

## The repo

`main` is as clean as promised. It has three weeks of history from ren (the founder), mei, jules (the intern) and dependabot: a few direct pushes from ren and a run of squash-merged PRs, ending with "move repo to GitCafe". The README explains why the PRs themselves aren't on GitCafe: the repo moved from GitHub, and only the git history came along.

![The commit history of main: "move repo to GitCafe" by ren 17h ago, then "new tagline", "Quickstart: session expiry (#11)", "Changelog (#9)", a dependabot vitepress bump (#7) and older squash-merged PRs](evidence/02-main-history.png)

No commit on `main` has ever contained a secrets file. But `src/worker.js` serves the site out of a private Backblaze B2 bucket using two secrets, and `.gitignore` lists the file they live in locally, `.dev.vars` (where Cloudflare's `wrangler dev` reads secrets from):

```text
node_modules/
docs/.vitepress/cache/
docs/.vitepress/dist/
.wrangler/
.dev.vars
```

The README even says so: "`wrangler dev` reads the B2 credentials from `.dev.vars` (`B2_KEY_ID`, `B2_APP_KEY`)". So the secret is a B2 key, added around the time the worker was. The squash commit that brought the worker in still says what happened, because GitHub-style squash messages list the commits of the branch they came from:

![The commit "Serve docs from B2 at the edge (#3)" by jules, committed by ren. Its message lists four branch commits: worker that serves the build from a private b2 bucket, wrangler scripts and local dev config, remove .dev.vars, retry once when the b2 token expires](evidence/03-squash-3.png)

A squash merge copies only the end result onto `main`. The branch's own commits stay on the branch, and nobody deleted the branches. The **Branches** tab still lists all eleven PR branches besides `main`, merged and unmerged:

![The Branches tab: dependabot/npm_and_yarn/vitepress-1.6.4, docs/changelog, docs/cli-reference, docs/faq, docs/quickstart, jules/b2-worker, jules/local-search, main (default), mei/enrol-spelling, mei/session-expiry, ren/license and ren/pricing-page](evidence/04-branches.png)

`jules/b2-worker` has the four commits from the squash message. The second, "wrangler scripts and local dev config", adds `.dev.vars`, and the next one deletes it again:

![The commit "wrangler scripts and local dev config" by jules on jules/b2-worker. The diff adds .dev.vars with B2_KEY_ID="003bbf190c458670000000005" and B2_APP_KEY="K003XVJa6C5iWSSZ2MWlDAAkQm/lUEo"](evidence/05-dev-vars-commit.png)

```text
B2_KEY_ID="003bbf190c458670000000005"
B2_APP_KEY="K003XVJa6C5iWSSZ2MWlDAAkQm/lUEo"
```

## What the key can do

The FAQ says nothing ever needs rotating, so the key should still work. The B2 command line tool is `pip install b2` (or `uvx --from b2 b2 ...`). Authorising prints what the key is allowed to do (session token fields left out here):

```text
$ b2 account authorize 003bbf190c458670000000005 K003XVJa6C5iWSSZ2MWlDAAkQm/lUEo
{
    ...
    "allowed": {
        "buckets": [
            {
                "id": "3b3b2f2179403cd4a5280617",
                "name": "tessera-docs-site"
            },
            {
                "id": "bbfb2f4179403cd4a5280617",
                "name": "tessera-backups"
            }
        ],
        "capabilities": [
            "listBuckets",
            "listFiles",
            "readFiles"
        ],
        "namePrefix": null
    },
    ...
    "isMasterKey": false,
    "s3endpoint": "https://s3.eu-central-003.backblazeb2.com"
}
```

`b2 account get` shows the same. The key is read-only and restricted to two buckets. The Worker only ever needs `tessera-docs-site` (the `B2_BUCKET` in `wrangler.jsonc`, which only holds the built docs), but whoever made the key also gave it `tessera-backups`. Listing buckets fails for a key restricted to buckets, but the error names the same two:

```text
$ b2 bucket list
ERROR: Application key is restricted to buckets: ['tessera-docs-site', 'tessera-backups']
```

## The backups

```text
$ b2 ls -r b2://tessera-backups
README.txt
exports/fleet-nightly.csv
ops/restore-log.txt
```

A README, a nightly fleet export and an ops log. The log tells the rest of the story:

```text
$ b2 file cat b2://tessera-backups/ops/restore-log.txt
2026-11-17 ren: created bucket
2026-11-18 ren: gave jules a read-only key for the docs worker (it only needs tessera-docs-site)
2026-11-30 ren: nightly fleet export now goes to exports/fleet-nightly.csv
2026-12-02 ren: dashboard ate last night's fleet export, pulled the one before out of the version history. versioning saved us!!
2026-12-02 ren: dropped the seed round data room in exports/ so the GPs can grab it
2026-12-04 ren: legal says the data room can't sit here. hid exports/seed-dataroom.md, will purge properly once the round closes
```

The data room isn't in the listing, and asking for it by name fails:

```text
$ b2 file cat b2://tessera-backups/exports/seed-dataroom.md
ERROR: File not present
```

But B2 doesn't delete a file when you "hide" it. Hiding adds a new version that marks the file as gone, and every earlier version is kept until someone deletes it explicitly, which is the "version history" the log already mentions. Listing every version shows it:

```text
$ b2 ls -r -l --versions b2://tessera-backups
4_zbbfb2f4179403cd4a5280617_f10807c7339b09250_d20261203_m195218_c003_v0312034_t0038_u01796327538983  upload  2026-12-03  19:52:18        160  README.txt
4_zbbfb2f4179403cd4a5280617_f10807c7339b092bc_d20261203_m195220_c003_v0312034_t0058_u01796327540814  upload  2026-12-03  19:52:20        337  exports/fleet-nightly.csv
4_zbbfb2f4179403cd4a5280617_f10807c7339b092a2_d20261203_m195220_c003_v0312034_t0007_u01796327540378  upload  2026-12-03  19:52:20        337  exports/fleet-nightly.csv
4_zbbfb2f4179403cd4a5280617_f10807c7339b0927c_d20261203_m195219_c003_v0312034_t0033_u01796327539725  upload  2026-12-03  19:52:19        337  exports/fleet-nightly.csv
4_zbbfb2f4179403cd4a5280617_f4916beffdd42e66d_d20261203_m195222_c003_v7007000_t0000_u01796327542829    hide  2026-12-03  19:52:22          0  exports/seed-dataroom.md
4_zbbfb2f4179403cd4a5280617_f10807c7339b092dc_d20261203_m195221_c003_v0312034_t0019_u01796327541278  upload  2026-12-03  19:52:21        499  exports/seed-dataroom.md
4_zbbfb2f4179403cd4a5280617_f10807c7339b092f2_d20261203_m195221_c003_v0312034_t0000_u01796327541825  upload  2026-12-03  19:52:21        545  ops/restore-log.txt
```

`exports/seed-dataroom.md` has two entries: the `hide` marker and, under it, the original 499-byte upload. An old version downloads by its file ID (the first column):

```text
$ b2 file download b2id://4_zbbfb2f4179403cd4a5280617_f10807c7339b092dc_d20261203_m195221_c003_v0312034_t0019_u01796327541278 dataroom.md
File name:           exports/seed-dataroom.md
File id:             4_zbbfb2f4179403cd4a5280617_f10807c7339b092dc_d20261203_m195221_c003_v0312034_t0019_u01796327541278
Output file path:    /tmp/tessera/dataroom.md
File size:           499
Content type:        text/markdown
Content sha1:        dd80be069decbdc6fa793d73cdcf4161799b8160
Encryption:          mode=SSE-B2, algorithm=AES256
Retention:           none
Legal hold:          <unset>
INFO src_last_modified_millis: 1796199000000
Checksum matches
Download finished
$ cat dataroom.md
# Tessera seed round: data room

CONFIDENTIAL. For prospective investors only. Do not forward.

## The round

- Raising: $4M seed on a post-money SAFE
- Public line: "4x oversubscribed"
- Signed: 0
- Soft commits: 1 (ren's uncle, "probably, after Chinese New Year")

## Traction

- Nodes in fleet: 6 (one is the Pi under ren's desk, offline for days)
- Paying customers: 0
- Customers in the group chat: 2

## Access

Data room access code for the follow-up call:

CYBLTZ2026{1_L0v3_squ45H_m3rg1ng}
```

So the key was deleted from `main` but not from the branch, and the data room was hidden in the bucket but not deleted. Neither was ever rotated.

## Other ways in

- The S3-compatible API works too. B2 accepts the key ID and key as an S3 access key and secret against the `s3endpoint` from the authorise output (`https://s3.eu-central-003.backblazeb2.com`). `aws s3api list-object-versions --bucket tessera-backups` shows the hide as a delete marker on top of the data room's surviving version, which `get-object --version-id` then downloads.
- Reading the backups through the docs site doesn't work: the Worker refuses any path that could reach outside the site bucket, so the key is the only way in.
- The upload times in the listing and file IDs are the real setup times (2026-12-03 UTC), not the story's dates. The story's dates are in the files themselves and in each file's `src_last_modified_millis`.

## Flag

```text
CYBLTZ2026{1_L0v3_squ45H_m3rg1ng}
```

## Solve Script

`sol/solve.py` does the B2 half the same way: given the key, it goes through the buckets named in the key's permissions, lists every version, and downloads the earlier upload of any file that has a hide marker:

```text
$ uv run sol/solve.py 003bbf190c458670000000005 K003XVJa6C5iWSSZ2MWlDAAkQm/lUEo
capabilities: ['listBuckets', 'readFiles', 'listFiles']
bucket tessera-docs-site
bucket tessera-backups
  exports/seed-dataroom.md is hidden; downloading its earlier version 4_zbbfb2f4179403cd4a5280617_f10807c7339b092dc_d20261203_m195221_c003_v0312034_t0019_u01796327541278
CYBLTZ2026{1_L0v3_squ45H_m3rg1ng}
```
