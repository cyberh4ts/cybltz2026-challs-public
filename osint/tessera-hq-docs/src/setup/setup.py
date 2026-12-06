# /// script
# requires-python = ">=3.11"
# dependencies = ["b2sdk>=2.13,<3"]
# ///
"""Set up the Backblaze B2 side of tessera-hq/docs.

    uv run setup.py buckets   # create the two private buckets
    uv run setup.py site      # upload the VitePress build (bun run docs:build in src/docs first)
    uv run setup.py backups   # fill the backups bucket once, ending with the hidden data room
    uv run setup.py key       # create the read-only key that goes into .dev.vars
    uv run setup.py check     # read-only: everything a player needs works, and nothing more

Environment:
    B2_ADMIN_KEY_ID, B2_ADMIN_KEY   a key that can create buckets, keys and files
                                    (buckets, site, backups, key)
    B2_LEAK_KEY_ID, B2_LEAK_KEY     the key printed by `key` (check)
    DOCS_URL                        optional, the deployed Worker URL (check)
"""

import argparse
import datetime as dt
import io
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

from b2sdk.v3 import B2Api, InMemoryAccountInfo
from b2sdk.v3.exception import NonExistentBucket

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"
# B2 bucket names are global. If one is taken, change B2_BUCKET in src/docs/wrangler.jsonc
# (read here) and the sync target in src/docs/package.json, or BACKUP_BUCKET below.
SITE_BUCKET = re.search(
    r'"B2_BUCKET":\s*"([^"]+)"', (DOCS / "wrangler.jsonc").read_text()
)[1]
BACKUP_BUCKET = "tessera-backups"
HIDDEN = "exports/seed-dataroom.md"
NIGHTLY = "exports/fleet-nightly.csv"
RESTORE_LOG = "ops/restore-log.txt"
KEY_NAME = "docs-worker-readonly"
LEAK_CAPABILITIES = {"listBuckets", "listFiles", "readFiles"}

SITE_DIR = DOCS / "docs" / ".vitepress" / "dist"
BACKUP_DIR = HERE / "backups"
# The flag CTFd accepts.
FLAG = re.search(
    r"CYBLTZ2026\{[^}]+\}", (HERE.parent.parent / "challenge.yml").read_text()
)[0]
SGT = ZoneInfo("Asia/Singapore")
TODAY = dt.datetime.now(SGT).date()

mimetypes.add_type("font/woff2", ".woff2")


def login(api, id_var, key_var):
    try:
        api.authorize_account(os.environ[id_var], os.environ[key_var])
    except KeyError as missing:
        sys.exit(f"set {missing.args[0]}")


def bucket(api, name):
    try:
        found = api.get_bucket_by_name(name)
    except NonExistentBucket:
        sys.exit(f"bucket {name} does not exist, run `buckets` first")
    if found.type_ != "allPrivate":
        sys.exit(
            f"bucket {name} is {found.type_}; make it private before uploading anything"
        )
    return found


def at(days_ago, hhmm):
    """Milliseconds since the epoch for HH:MM Singapore time, days_ago days before today."""
    hour, minute = map(int, hhmm.split(":"))
    day = TODAY - dt.timedelta(days=days_ago)
    when = dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=SGT)
    return int(when.timestamp() * 1000)


def render(text, night=1):
    """Fill {D-n} with the date n days ago and {NIGHT} with the export's night."""

    def ago(days):
        return (TODAY - dt.timedelta(days=days)).isoformat()

    text = re.sub(r"\{D-(\d+)\}", lambda m: ago(int(m[1])), text)
    return text.replace("{NIGHT}", ago(night))


def read(name):
    return (BACKUP_DIR / name).read_text()


def upload(b, name, data, when=None):
    """Upload one file. B2 stamps the real upload time; `when` (ms) becomes its modified time."""
    ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
    info = {"src_last_modified_millis": str(when)} if when else {}
    b.upload_bytes(data, name, content_type=ctype, file_info=info)
    print(f"  {b.name}/{name}")


def cmd_buckets(api):
    for name in (SITE_BUCKET, BACKUP_BUCKET):
        if api.list_buckets(bucket_name=name):
            print(f"{name}: exists")
        else:
            # No lifecycle rules: B2's default keeps every version, which the challenge relies on.
            api.create_bucket(name, "allPrivate")
            print(f"{name}: created (private)")


def cmd_site(api):
    if not (SITE_DIR / "index.html").exists():
        sys.exit(
            f"no build at {SITE_DIR}: run `bun install --no-save && bun run docs:build` in src/docs"
        )
    b = bucket(api, SITE_BUCKET)
    # Matches the last docs commit, "move repo to GitCafe" (1 day ago, 11:05).
    when = at(1, "11:20")
    for path in sorted(p for p in SITE_DIR.rglob("*") if p.is_file()):
        upload(b, path.relative_to(SITE_DIR).as_posix(), path.read_bytes(), when)


def cmd_backups(api):
    b = bucket(api, BACKUP_BUCKET)
    if any(b.ls(latest_only=False, recursive=True)):
        sys.exit(
            f"{BACKUP_BUCKET} already has files; this step only runs on an empty bucket"
        )
    upload(b, "README.txt", read("README.txt").encode(), at(17, "10:30"))
    # A few nights of the same export (each written at 02:00 the next morning), so ordinary
    # versioning shows up before the hidden file.
    for night in (4, 3, 2):
        upload(
            b, NIGHTLY, render(read(NIGHTLY), night).encode(), at(night - 1, "02:00")
        )
    upload(b, HIDDEN, read(HIDDEN).encode(), at(2, "16:10"))
    # The log's last line is the hide, which happens now.
    upload(b, RESTORE_LOG, render(read(RESTORE_LOG)).encode())
    b.hide_file(HIDDEN)
    print(f"  {b.name}/{HIDDEN}: hidden")


def cmd_key(api):
    if any(k.key_name == KEY_NAME for k in api.list_keys()):
        print(
            f"warning: a key named {KEY_NAME} already exists; delete it in the console if it was a test"
        )
    # Scoped to the two challenge buckets, so the key can't reach anything else in the account.
    ids = [bucket(api, name).id_ for name in (SITE_BUCKET, BACKUP_BUCKET)]
    key = api.create_key(sorted(LEAK_CAPABILITIES), KEY_NAME, bucket_ids=ids)
    print("Shown once. Put these in the .dev.vars commit and in the Worker secrets:\n")
    print(f'B2_KEY_ID="{key.id_}"')
    print(f'B2_APP_KEY="{key.application_key}"')


def cmd_check(api):
    ok = True

    def report(passed, what):
        nonlocal ok
        ok &= passed
        print(f"{'ok  ' if passed else 'FAIL'} {what}")

    allowed = api.account_info.get_allowed()
    caps = set(allowed["capabilities"])
    report(
        caps == LEAK_CAPABILITIES,
        f"key capabilities are exactly {sorted(LEAK_CAPABILITIES)} (got {sorted(caps)})",
    )
    names = {b["name"] for b in allowed.get("buckets") or []}
    report(
        names == {SITE_BUCKET, BACKUP_BUCKET},
        f"key is restricted to exactly the two challenge buckets (got {sorted(names) or 'no restriction'})",
    )
    # The key can't read bucket settings, so test privacy directly: no credentials, no file.
    for name, probe in ((SITE_BUCKET, "index.html"), (BACKUP_BUCKET, "README.txt")):
        url = f"{api.account_info.get_download_url()}/file/{name}/{probe}"
        try:
            urllib.request.urlopen(url, timeout=15)
            report(False, f"{name} is private (anyone can download {probe})")
        except urllib.error.HTTPError as e:
            report(
                e.code in (401, 403),
                f"{name} is private (anonymous download got {e.code})",
            )

    backups = api.get_bucket_by_name(BACKUP_BUCKET)
    latest = {fv.file_name for fv, _ in backups.ls(recursive=True)}
    report(HIDDEN not in latest, f"{HIDDEN} is missing from a normal listing")

    versions = list(backups.list_file_versions(HIDDEN))
    actions = [fv.action for fv in versions]
    report(
        actions[:2] == ["hide", "upload"], f"{HIDDEN} versions, newest first: {actions}"
    )
    uploads = [fv for fv in versions if fv.action == "upload"]
    if uploads:
        dest = io.BytesIO()
        api.download_file_by_id(uploads[0].id_).save(dest)
        report(
            FLAG.encode() in dest.getvalue(),
            f"the hidden version downloads by file ID and has {FLAG} (from challenge.yml)",
        )

    if url := os.environ.get("DOCS_URL"):
        try:
            # Cloudflare rejects Python's default user agent.
            req = urllib.request.Request(
                url.rstrip("/") + "/quickstart",
                headers={"User-Agent": "cybltz-challenge-setup"},
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                report(b"Tessera" in r.read(), f"{url} serves the docs")
        except OSError as e:
            report(False, f"{url} serves the docs ({e})")

    sys.exit(0 if ok else 1)


COMMANDS = {
    "buckets": cmd_buckets,
    "site": cmd_site,
    "backups": cmd_backups,
    "key": cmd_key,
    "check": cmd_check,
}


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=COMMANDS)
    args = parser.parse_args()
    api = B2Api(InMemoryAccountInfo())
    key = "B2_LEAK" if args.command == "check" else "B2_ADMIN"
    login(api, f"{key}_KEY_ID", f"{key}_KEY")
    COMMANDS[args.command](api)


if __name__ == "__main__":
    main()
