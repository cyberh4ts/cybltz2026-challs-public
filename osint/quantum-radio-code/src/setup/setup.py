"""Set up the external parts of Quantum Radio Code (Cloudflare page, Bluesky handle history).

Run in this order, a few days apart for the two Bluesky steps:

    python setup.py site          # DNS record + deploy the log page Worker
    python setup.py old-handle    # handle -> relay-67.cyberh4ts.com
    python setup.py post          # post the next line of posts.txt (run daily by a timer)
    python setup.py new-handle    # handle -> cybl1tz.bsky.social, drop TXT
    python setup.py check         # read-only: page, handle, audit log, crt.sh

Add --dry-run to any step to print what it would change without changing anything.

Environment:
    CLOUDFLARE_API_TOKEN  token with Zone:Read, DNS:Edit and Workers Routes:Edit on the
                          zone, and Workers Scripts:Edit on the account (site, *-handle)
    BSKY_IDENTIFIER       the account's email or DID, not its handle (that changes)
    BSKY_APP_PASSWORD     an app password from Settings > Privacy and security

The Bluesky account itself has to be created by hand first (signup needs email
verification). Create it as cybl1tz.bsky.social.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ZONE = "cyberh4ts.com"
OLD_HANDLE = f"relay-67.{ZONE}"  # the device name (firmware config.h) as a subdomain
NEW_HANDLE = "cybl1tz.bsky.social"
ATPROTO_TXT = f"_atproto.{OLD_HANDLE}"
SGT = ZoneInfo("Asia/Singapore")
POST_HOURS = (10, 22)  # daily posts only go out between 10:00 and 22:00 SGT
HOLD = "[after new-handle] "  # posts.txt prefix: hold the line until new-handle has run
PAGE_MARKER = 'device name "dbg-test"'  # something only the log page contains

HERE = Path(__file__).resolve().parent
SITE_DIR = HERE.parent / "site"
UA = {"User-Agent": "cybltz-challenge-setup"}

DRY = False


def log(msg):
    print(msg, flush=True)


def http(method, url, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {**UA, **(headers or {})}
    if data is not None:
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, decode(r.read())
    except urllib.error.HTTPError as e:
        return e.code, decode(e.read())
    except (urllib.error.URLError, TimeoutError) as e:
        return 0, str(getattr(e, "reason", e))  # DNS failure, refused, timed out


def decode(raw):
    try:
        return json.loads(raw)
    except ValueError:
        return raw.decode(errors="replace")


def get_json(url):
    """GET that must succeed: a failed read shouldn't look like an empty answer."""
    status, res = http("GET", url)
    if status != 200 or not isinstance(res, (dict, list)):
        sys.exit(f"GET {url} failed ({status}): {str(res)[:200]}")
    return res


def wait_for(pred, tries, fail):
    for _ in range(tries):
        if pred():
            return
        time.sleep(5)
    sys.exit(fail)


def need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"set {name} (see the top of this file)")
    return v


# ---------------------------------------------------------------- Cloudflare


class Cloudflare:
    API = "https://api.cloudflare.com/client/v4"

    def __init__(self):
        self.token = need("CLOUDFLARE_API_TOKEN")
        zones = self.call("GET", f"/zones?name={ZONE}")
        if not zones:
            sys.exit(f"token can't see zone {ZONE}")
        self.zone = zones[0]["id"]
        self.account = zones[0]["account"]["id"]

    def call(self, method, path, body=None):
        status, res = http(
            method, self.API + path, body, {"Authorization": f"Bearer {self.token}"}
        )
        if not isinstance(res, dict) or not res.get("success"):
            sys.exit(f"Cloudflare {method} {path} failed ({status}): {res}")
        return res["result"]

    def find(self, rtype, name):
        q = urllib.parse.urlencode({"type": rtype, "name": name})
        return self.call("GET", f"/zones/{self.zone}/dns_records?{q}")

    def upsert(self, rtype, name, content, proxied=False):
        rec = {
            "type": rtype,
            "name": name,
            "content": content,
            "ttl": 1,
            "proxied": proxied,
        }
        existing = self.find(rtype, name)
        if existing and all(
            existing[0].get(k) == v for k, v in rec.items() if k != "ttl"
        ):
            log(f"  {rtype} {name} already set")
            return
        verb = "update" if existing else "create"
        log(f"  {verb} {rtype} {name} -> {content}" + (" (proxied)" if proxied else ""))
        if DRY:
            return
        if existing:
            self.call(
                "PATCH", f"/zones/{self.zone}/dns_records/{existing[0]['id']}", rec
            )
        else:
            self.call("POST", f"/zones/{self.zone}/dns_records", rec)

    def delete(self, rtype, name):
        for r in self.find(rtype, name):
            log(f"  delete {rtype} {name}")
            if not DRY:
                self.call("DELETE", f"/zones/{self.zone}/dns_records/{r['id']}")


def txt_visible(name, want):
    """Ask a public resolver whether the TXT record is live yet."""
    q = urllib.parse.urlencode({"name": name, "type": "TXT"})
    _, res = http(
        "GET",
        f"https://cloudflare-dns.com/dns-query?{q}",
        headers={"Accept": "application/dns-json"},
    )
    answers = res.get("Answer", []) if isinstance(res, dict) else []
    return any(want in a.get("data", "") for a in answers)


# ------------------------------------------------------------------- Bluesky


class Bluesky:
    def __init__(self):
        ident, pw = need("BSKY_IDENTIFIER"), need("BSKY_APP_PASSWORD")
        status, s = http(
            "POST",
            "https://bsky.social/xrpc/com.atproto.server.createSession",
            {"identifier": ident, "password": pw},
        )
        if status != 200:
            sys.exit(f"Bluesky login failed ({status}): {s}")
        self.did, self.handle, self.jwt = s["did"], s["handle"], s["accessJwt"]
        # Talk to the account's own PDS from here on.
        svc = [x for x in s["didDoc"]["service"] if x["id"] == "#atproto_pds"]
        self.pds = svc[0]["serviceEndpoint"]
        log(f"  logged in as {self.handle} ({self.did})")

    def call(self, nsid, body):
        status, res = http(
            "POST",
            f"{self.pds}/xrpc/{nsid}",
            body,
            {"Authorization": f"Bearer {self.jwt}"},
        )
        if status != 200:
            sys.exit(f"Bluesky {nsid} failed ({status}): {res}")
        return res

    def set_handle(self, handle):
        if self.handle == handle:
            log(f"  handle already {handle}")
            return
        log(f"  handle {self.handle} -> {handle}")
        if not DRY:
            self.call("com.atproto.identity.updateHandle", {"handle": handle})
            self.handle = handle

    def post(self, text):
        log(f"  post: {text}")
        if DRY:
            return
        now = (
            datetime.now(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        record = {
            "$type": "app.bsky.feed.post",
            "text": text,
            "createdAt": now,
            "langs": ["en"],
        }
        self.call(
            "com.atproto.repo.createRecord",
            {"repo": self.did, "collection": "app.bsky.feed.post", "record": record},
        )


def posts():
    """posts.txt as (text, held) pairs; held lines wait for new-handle."""
    lines = [ln.strip() for ln in (HERE / "posts.txt").read_text().splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("#")]
    return [(ln.removeprefix(HOLD), ln.startswith(HOLD)) for ln in lines]


def resolve(handle):
    q = urllib.parse.urlencode({"handle": handle})
    status, res = http(
        "GET",
        f"https://public.api.bsky.app/xrpc/com.atproto.identity.resolveHandle?{q}",
    )
    return res.get("did") if status == 200 and isinstance(res, dict) else None


def audit_handles(did):
    seen = []
    for entry in get_json(f"https://plc.directory/{did}/log/audit"):
        for aka in entry.get("operation", {}).get("alsoKnownAs", []):
            h = aka.removeprefix("at://")
            if not seen or seen[-1] != h:
                seen.append(h)
    return seen


# --------------------------------------------------------------------- steps


def step_site():
    log("Cloudflare: DNS record for the Worker route")
    cf = Cloudflare()
    # Placeholder address: the proxied record only exists so the route has a hostname.
    # Cloudflare still answers over both IPv4 and IPv6 for it.
    cf.upsert("A", OLD_HANDLE, "192.0.2.1", proxied=True)

    log(
        "Cloudflare: deploy the log page Worker (route, not a Custom Domain, see wrangler.jsonc)"
    )
    runner = ["bunx"] if shutil.which("bunx") else ["npx", "--yes"]
    cmd = [*runner, "wrangler@4", "deploy"] + (["--dry-run"] if DRY else [])
    env = {**os.environ, "CLOUDFLARE_ACCOUNT_ID": cf.account}
    subprocess.run(cmd, cwd=SITE_DIR, env=env, check=True)
    if not DRY:
        check_page(wait=True)


def step_old_handle():
    log("Bluesky + Cloudflare: switch to the old handle")
    bs, cf = Bluesky(), Cloudflare()
    want = f"did={bs.did}"
    cf.upsert("TXT", ATPROTO_TXT, f'"{want}"')
    if not DRY:
        log("  waiting for the TXT record to be visible")
        wait_for(
            lambda: txt_visible(ATPROTO_TXT, want),
            30,
            "TXT record never showed up in public DNS",
        )
    bs.set_handle(OLD_HANDLE)
    if not DRY:
        wait_for(
            lambda: resolve(OLD_HANDLE) == bs.did,
            12,
            f"{OLD_HANDLE} doesn't resolve to the account yet",
        )
        log(f"  ok   {OLD_HANDLE} resolves to {bs.did}")
    log("Done. Run `python setup.py post` once a day for the filler posts.")
    log("When it's time, run: python setup.py new-handle")


def step_new_handle():
    log("Bluesky + Cloudflare: switch to the new handle")
    bs, cf = Bluesky(), Cloudflare()
    if OLD_HANDLE not in audit_handles(bs.did):
        sys.exit(f"{OLD_HANDLE} isn't in the audit log yet; run old-handle first")
    bs.set_handle(NEW_HANDLE)
    # The TXT record is no longer needed; the audit log keeps the old handle.
    cf.delete("TXT", ATPROTO_TXT)
    if not DRY:
        log("  waiting for the new handle to resolve")
        wait_for(
            lambda: (
                resolve(NEW_HANDLE) == bs.did
                and audit_handles(bs.did)[-1] == NEW_HANDLE
            ),
            24,
            f"{NEW_HANDLE} doesn't resolve to the account yet; run check later",
        )
        step_check()


def step_post():
    """Post the next unposted line of posts.txt, at most once per SGT day."""
    log("Bluesky: daily post")
    now = datetime.now(SGT)
    if not POST_HOURS[0] <= now.hour < POST_HOURS[1]:
        log(f"  outside {POST_HOURS[0]}:00-{POST_HOURS[1]}:00 SGT, skipping")
        return
    bs = Bluesky()
    records, cursor = [], None
    while True:
        params = {"repo": bs.did, "collection": "app.bsky.feed.post", "limit": 100}
        q = urllib.parse.urlencode({**params, **({"cursor": cursor} if cursor else {})})
        res = get_json(f"{bs.pds}/xrpc/com.atproto.repo.listRecords?{q}")
        records += [r["value"] for r in res.get("records", [])]
        cursor = res.get("cursor")
        if not cursor or not res.get("records"):
            break
    days = {
        datetime.fromisoformat(r["createdAt"]).astimezone(SGT).date() for r in records
    }
    if now.date() in days:
        log("  already posted today, skipping")
        return
    done = {r.get("text") for r in records}
    queue = [(t, held) for t, held in posts() if t not in done]
    if any(held for _, held in queue) and not (
        bs.handle == NEW_HANDLE and OLD_HANDLE in audit_handles(bs.did)
    ):
        # The hint says the handle changed, so it can't go out before it has.
        log(f"  holding {HOLD.strip()} lines until the handle is back to {NEW_HANDLE}")
        queue = [(t, held) for t, held in queue if not held]
    queue = [t for t, _ in queue]
    if not queue:
        log("  posts.txt is used up, nothing to post")
        return
    bs.post(queue[0])
    log(f"  {len(queue) - 1} left in posts.txt")


def check_page(wait=False):
    url = f"https://{OLD_HANDLE}/"
    for _ in range(24 if wait else 1):
        status, body = http("GET", url)
        if status == 200 and PAGE_MARKER in str(body):
            log(f"  ok   {url} serves the log page")
            return True
        if wait:
            time.sleep(5)
    log(f"  FAIL {url} -> {status}")
    return False


def step_check():
    log("Checks")
    ok = check_page()
    did = resolve(NEW_HANDLE)
    log(f"  {'ok  ' if did else 'FAIL'} {NEW_HANDLE} resolves to {did}")
    ok &= bool(did)
    if did:
        handles = audit_handles(did)
        good = OLD_HANDLE in handles and handles[-1] == NEW_HANDLE
        log(f"  {'ok  ' if good else 'FAIL'} audit log handles: {' -> '.join(handles)}")
        ok &= good
    status, certs = http("GET", f"https://crt.sh/?q={OLD_HANDLE}&output=json")
    if status == 200 and isinstance(certs, list):
        log(
            f"  {'ok  ' if not certs else 'FAIL'} crt.sh lists {len(certs)} certificate(s) for {OLD_HANDLE}"
        )
        ok &= not certs
    else:
        log(f"  ??   crt.sh didn't answer ({status}); try again later")
    sys.exit(0 if ok else 1)


STEPS = {
    "site": step_site,
    "old-handle": step_old_handle,
    "post": step_post,
    "new-handle": step_new_handle,
    "check": step_check,
}


def main():
    global DRY
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("step", choices=STEPS)
    p.add_argument(
        "--dry-run", action="store_true", help="print changes instead of making them"
    )
    a = p.parse_args()
    DRY = a.dry_run
    if DRY:
        log("(dry run: nothing will be changed)")
    STEPS[a.step]()


if __name__ == "__main__":
    main()
