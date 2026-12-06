"""Build the Tessera docs repo with three weeks of forged history, ready to push to GitCafe.

    python build_repo.py <new-dir> <B2_KEY_ID> <B2_APP_KEY> [--email-domain DOMAIN]

Every commit, branch and squash merge is made locally with backdated author and committer
dates (Singapore time, relative to today), so nothing depends on when it is pushed. PRs only
exist as "(#n)" squash commits on main: in-world, the repo moved from GitHub to GitCafe and
only the git history came along. Then push every branch:

    cd <new-dir>
    git remote add origin https://git.cafe/tessera-hq/docs.git
    git push origin --all

Earlier versions of each file are derived from the final files in src/docs, so main always
ends up identical to src/docs. The key only ever exists in jules/b2-worker.
"""

import argparse
import datetime as dt
import json
import os
import re
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

DOCS = Path(__file__).resolve().parent.parent / "docs"
SGT = ZoneInfo("Asia/Singapore")
TODAY = dt.datetime.now(SGT).date()
# GitHub's real address for its dependency bot, as it appears in any repo mirrored from GitHub.
BOT = ("dependabot[bot]", "49699333+dependabot[bot]@users.noreply.github.com")


def at(days_ago, hhmm):
    hour, minute = map(int, hhmm.split(":"))
    day = TODAY - dt.timedelta(days=days_ago)
    return dt.datetime(
        day.year, day.month, day.day, hour, minute, tzinfo=SGT
    ).isoformat()


def final(path):
    return (DOCS / path).read_text()


def swap(text, *pairs):
    """Replace each (this, with_that) pair, failing loudly if `this` has gone from the text."""
    for this, that in pairs:
        assert this in text, f"{this!r} not found"
        text = text.replace(this, that)
    return text


def older(path, *undo):
    """The final file with each (final_text, earlier_text) swap undone."""
    return swap(final(path), *undo)


def upto(text, heading):
    """Everything before `heading`, as the page looked before that section was written."""
    assert heading in text, f"{heading!r} not found"
    return text[: text.index(heading)]


# Earlier states of the files, oldest first.
TAGLINE = "Every machine in your fleet proves who it is before it gets anything. No shared passwords, no secrets on the wire. Ever."
INDEX_V1 = older(
    "docs/index.md", (TAGLINE, "Identity for every machine in your fleet.")
)
INDEX_V2 = older(
    "docs/index.md",
    (TAGLINE, "Every machine in your fleet proves who it is. No shared passwords."),
)

INTRO = (
    "This gets one node enrolled and attested against your controller. You need the controller's URL, which your Tessera admin can give you.",
    "This guide walks you through getting one node enrolled and attested against your controller from scratch. You will need the URL of your controller, which your Tessera admin can give you, and about two minutes of your time.",
)
CLICK = (
    "Prefer clicking? Everything below also works from the controller console in your browser.\n\n",
    "",
)
ENROL = ("## 3. Enrol the node", "## 3. Enroll the node")
SESSION = ("✓ attested · session valid for 1h", "✓ attested")
QUICK_V1 = older("docs/quickstart.md", INTRO, CLICK, ENROL, SESSION)
QUICK_V2 = older("docs/quickstart.md", ENROL, SESSION)
QUICK_V3 = older("docs/quickstart.md", SESSION)
QUICK_V4 = older(
    "docs/quickstart.md",
    ("✓ attested · session valid for 1h", "✓ attested · session valid for 60 minutes"),
)

TYPO = ("It is generated when", "Its generated when")
EXPIRE = (" and expire on their own.", ".")
CONCEPTS_V1 = older("docs/concepts.md", TYPO, EXPIRE)
CONCEPTS_V2 = older("docs/concepts.md", EXPIRE)

CLI_SPELLING = (
    "its enrolment secret with the controller.",
    "its enrollment secret with the controller.",
)
CONTRACTION = ("Could not reach the controller.", "Couldn't reach the controller.")
CLI_V1 = upto(older("docs/cli.md", CLI_SPELLING), "\n## Exit codes")
CLI_V2 = older("docs/cli.md", CLI_SPELLING, CONTRACTION)
CLI_V3 = older("docs/cli.md", CLI_SPELLING)

FAQ_SPELLED = older("docs/faq.md", ("Enrol the node again", "Enroll the node again"))
FAQ_V1 = upto(FAQ_SPELLED, "\n## Can I self-host")
FAQ_V2 = upto(FAQ_SPELLED, "\n## Where do I report")

MIT = ("\nThe worker code in src/ is licensed under the MIT License.\n", "")
CC_URL = (
    "(CC BY 4.0):\nhttps://creativecommons.org/licenses/by/4.0/\n",
    "(CC BY 4.0).\n",
)
LICENSE_V1 = older("LICENSE", MIT, CC_URL, ("Copyright (c) 2026", "Copyright (c) 2025"))
LICENSE_V2 = older("LICENSE", MIT, CC_URL)
LICENSE_V3 = older("LICENSE", MIT)

CHANGELOG_V2 = older("docs/changelog.md", (" ⚡", ""))
CHANGELOG_V1 = (
    upto(CHANGELOG_V2, "## 0.3.0") + CHANGELOG_V2[CHANGELOG_V2.index("## 0.2.0") :]
)

WORKER_V1 = older(
    "src/worker.js",
    (
        "async function fetchObject(env, name, retry = true) {",
        "async function fetchObject(env, name) {",
    ),
    (
        "\tif (res.status === 401 && retry) {\n"
        "\t\t// B2 auth tokens expire after 24 hours.\n"
        "\t\tawait res.body?.cancel();\n"
        "\t\tif (session === current) session = null;\n"
        "\t\treturn fetchObject(env, name, false);\n"
        "\t}\n",
        "",
    ),
)

PACKAGE_V1 = (
    json.dumps(
        {
            "name": "tessera-docs",
            "private": True,
            "type": "module",
            "scripts": {
                "docs:dev": "vitepress dev docs",
                "docs:build": "vitepress build docs",
            },
            "devDependencies": {"vitepress": "^1.6.3"},
        },
        indent="\t",
    )
    + "\n"
)

PACKAGE_V2 = older("package.json", ('"vitepress": "^1.6.4"', '"vitepress": "^1.6.3"'))

README_V1 = "# tessera-docs\n\nPublic docs for Tessera, built with VitePress.\n\n```sh\nbun install\nbun run docs:dev\n```\n"
MOVED = "\nThis repo moved here from GitHub, so PR numbers like (#12) in older commit messages refer to the old repo.\n"
README_V2 = older("README.md", (MOVED, ""))

GITIGNORE_V1 = older(".gitignore", (".dev.vars\n", ""))

# Whatever the edit link points at, so renaming the GitCafe repo doesn't break the history.
EDIT_LINK = re.search(
    r"\t\teditLink: \{\n.*?\n\t\t\},\n", final("docs/.vitepress/config.mjs"), re.S
)[0]
CONFIG_V1 = older("docs/.vitepress/config.mjs", (EDIT_LINK, ""))
FOOTER = "\t\tfooter: {"
CONFIG_SEARCH_V1 = swap(
    CONFIG_V1, (FOOTER, '\t\tsearch: { provider: "local" },\n' + FOOTER)
)
CONFIG_SEARCH_V2 = swap(
    CONFIG_V1,
    (
        FOOTER,
        '\t\tsearch: { provider: "local", options: { detailedView: true } },\n'
        + FOOTER,
    ),
)
CONFIG_PRICING = swap(
    CONFIG_V1,
    (
        '{ text: "Changelog", link: "/changelog" },',
        '{ text: "Changelog", link: "/changelog" },\n\t\t\t\t\t{ text: "Pricing", link: "/pricing" },',
    ),
)
PRICING_V1 = "# Pricing\n\nFree during the beta.\n"
PRICING_V2 = "# Pricing\n\nFree during the beta. After that, talk to us.\n\n<!-- TODO: real numbers once the round closes -->\n"


class Repo:
    def __init__(self, path, people):
        self.path = Path(path)
        self.people = people
        if self.path.exists():
            raise SystemExit(f"{self.path} already exists")
        self.path.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args, env=None):
        return subprocess.run(
            ["git", "-C", str(self.path), *args],
            check=True,
            capture_output=True,
            text=True,
            # Keep the organiser's own git config (signing keys, hooks, templates) out of
            # the forged repo.
            env={
                **os.environ,
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_CONFIG_NOSYSTEM": "1",
                **(env or {}),
            },
        ).stdout

    def write(self, files):
        for name, text in files.items():
            target = self.path / name
            if text is None:
                self.git("rm", "-q", name)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            self.git("add", name)

    def commit(self, who, when, message, files=None, committer=None):
        if files:
            self.write(files)
        author = self.people[who]
        merger = self.people[committer or who]
        env = {
            "GIT_AUTHOR_NAME": author[0],
            "GIT_AUTHOR_EMAIL": author[1],
            "GIT_AUTHOR_DATE": when,
            "GIT_COMMITTER_NAME": merger[0],
            "GIT_COMMITTER_EMAIL": merger[1],
            "GIT_COMMITTER_DATE": when,
        }
        self.git("commit", "-q", "-m", message, env=env)

    def branch(self, name):
        self.git("checkout", "-q", "-B", name, "main")

    def squash(self, branch, number, title, who, when, merger="ren"):
        """Squash-merge like GitHub: one commit on main, branch commits listed in the body."""
        messages = self.git(
            "log", "--reverse", "--format=%s", f"main..{branch}"
        ).splitlines()
        body = "\n\n".join(f"* {m}" for m in messages)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--squash", branch)
        self.commit(who, when, f"{title} (#{number})\n\n{body}", committer=merger)


def build(path, key_id, app_key, domain):
    people = {name: (name, f"{name}@{domain}") for name in ("ren", "mei", "jules")}
    people["bot"] = BOT
    r = Repo(path, people)

    r.commit(
        "ren",
        at(20, "10:12"),
        "initial docs site",
        {
            "docs/index.md": INDEX_V1,
            "docs/.vitepress/config.mjs": CONFIG_V1,
            "README.md": README_V1,
            "package.json": PACKAGE_V1,
            ".gitignore": GITIGNORE_V1,
        },
    )
    r.commit("ren", at(20, "10:41"), "hero copy", {"docs/index.md": INDEX_V2})

    r.branch("docs/quickstart")
    r.commit(
        "mei", at(19, "15:20"), "quickstart page", {"docs/quickstart.md": QUICK_V1}
    )
    r.commit("mei", at(19, "17:05"), "concepts page", {"docs/concepts.md": CONCEPTS_V1})
    r.commit(
        "mei",
        at(18, "11:30"),
        "shorter intro, mention the console",
        {"docs/quickstart.md": QUICK_V2},
    )
    r.squash(
        "docs/quickstart", 1, "Quickstart and concepts pages", "mei", at(18, "12:02")
    )

    r.branch("ren/license")
    r.commit("ren", at(18, "16:44"), "add LICENSE", {"LICENSE": LICENSE_V1})
    r.commit("ren", at(18, "16:46"), "it's 2026", {"LICENSE": LICENSE_V2})
    r.commit("ren", at(18, "16:58"), "link the licence text", {"LICENSE": LICENSE_V3})
    r.squash("ren/license", 2, "Add LICENSE", "ren", at(18, "17:03"))

    r.branch("jules/b2-worker")
    r.commit(
        "jules",
        at(16, "14:10"),
        "worker that serves the build from a private b2 bucket",
        {"src/worker.js": WORKER_V1, "wrangler.jsonc": final("wrangler.jsonc")},
    )
    r.commit(
        "jules",
        at(16, "14:52"),
        "wrangler scripts and local dev config",
        {
            "package.json": PACKAGE_V2,
            "README.md": README_V2,
            ".dev.vars": f'B2_KEY_ID="{key_id}"\nB2_APP_KEY="{app_key}"\n',
        },
    )
    r.commit(
        "jules",
        at(16, "15:07"),
        "remove .dev.vars",
        {".dev.vars": None, ".gitignore": final(".gitignore")},
    )
    r.commit(
        "jules",
        at(15, "10:21"),
        "retry once when the b2 token expires",
        {"src/worker.js": final("src/worker.js")},
    )
    r.squash(
        "jules/b2-worker", 3, "Serve docs from B2 at the edge", "jules", at(15, "11:34")
    )

    r.commit(
        "ren",
        at(14, "09:40"),
        "license the worker code under MIT",
        {"LICENSE": final("LICENSE")},
    )

    r.branch("docs/cli-reference")
    r.commit("mei", at(14, "16:02"), "cli reference", {"docs/cli.md": CLI_V1})
    r.commit("mei", at(13, "10:12"), "exit codes", {"docs/cli.md": CLI_V2})
    r.commit(
        "mei",
        at(13, "10:31"),
        "no contractions in the reference",
        {"docs/cli.md": CLI_V3},
    )
    r.squash("docs/cli-reference", 4, "CLI reference", "mei", at(13, "10:40"))

    r.commit("ren", at(12, "09:15"), "typo", {"docs/concepts.md": CONCEPTS_V2})

    r.branch("docs/faq")
    r.commit("ren", at(11, "22:20"), "faq", {"docs/faq.md": FAQ_V1})
    r.commit("ren", at(11, "22:35"), "self-hosting question", {"docs/faq.md": FAQ_V2})
    r.commit("ren", at(11, "22:47"), "security contact", {"docs/faq.md": FAQ_SPELLED})
    r.squash("docs/faq", 5, "FAQ", "ren", at(11, "22:49"))

    r.branch("mei/enrol-spelling")
    r.commit(
        "mei",
        at(10, "14:20"),
        "enrol, not enroll, to match the console",
        {"docs/quickstart.md": QUICK_V3},
    )
    r.commit(
        "mei", at(10, "14:41"), "same in the faq", {"docs/faq.md": final("docs/faq.md")}
    )
    r.commit(
        "mei",
        at(10, "14:55"),
        "and the cli reference",
        {"docs/cli.md": final("docs/cli.md")},
    )
    r.squash(
        "mei/enrol-spelling", 6, "Use 'enrol' consistently", "mei", at(10, "15:30")
    )

    bump = "chore(deps-dev): bump vitepress from 1.6.3 to 1.6.4"
    r.branch("dependabot/npm_and_yarn/vitepress-1.6.4")
    r.commit("bot", at(9, "03:12"), bump, {"package.json": final("package.json")})
    r.squash("dependabot/npm_and_yarn/vitepress-1.6.4", 7, bump, "bot", at(9, "09:58"))

    r.branch("ren/pricing-page")  # PR 8, never merged
    r.commit(
        "ren", at(8, "01:30"), "pricing page (draft)", {"docs/pricing.md": PRICING_V1}
    )
    r.commit(
        "ren",
        at(8, "01:44"),
        "pricing in the sidebar",
        {"docs/.vitepress/config.mjs": CONFIG_PRICING},
    )
    r.commit(
        "ren", at(7, "09:10"), "hold off on numbers", {"docs/pricing.md": PRICING_V2}
    )

    r.branch("docs/changelog")
    r.commit("mei", at(7, "13:20"), "changelog", {"docs/changelog.md": CHANGELOG_V1})
    r.commit("mei", at(7, "13:48"), "0.3.0 notes", {"docs/changelog.md": CHANGELOG_V2})
    r.commit(
        "mei",
        at(7, "14:00"),
        "ren asked for the emoji",
        {"docs/changelog.md": final("docs/changelog.md")},
    )
    r.squash("docs/changelog", 9, "Changelog", "mei", at(7, "14:20"))

    r.branch("jules/local-search")  # PR 10, never merged
    r.commit(
        "jules",
        at(6, "16:40"),
        "local search (wip)",
        {"docs/.vitepress/config.mjs": CONFIG_SEARCH_V1},
    )
    r.commit(
        "jules",
        at(6, "17:02"),
        "detailed view?",
        {"docs/.vitepress/config.mjs": CONFIG_SEARCH_V2},
    )
    r.commit(
        "jules",
        at(5, "10:15"),
        "revert detailed view, too slow on mobile",
        {"docs/.vitepress/config.mjs": CONFIG_SEARCH_V1},
    )

    r.branch("mei/session-expiry")
    r.commit(
        "mei",
        at(5, "11:20"),
        "say how long a session lasts",
        {"docs/quickstart.md": QUICK_V4},
    )
    r.commit(
        "mei",
        at(5, "14:05"),
        "1h, matches the console",
        {"docs/quickstart.md": final("docs/quickstart.md")},
    )
    r.commit(
        "mei",
        at(4, "09:40"),
        "sessions expire on their own",
        {"docs/concepts.md": final("docs/concepts.md")},
    )
    r.squash(
        "mei/session-expiry", 11, "Quickstart: session expiry", "mei", at(4, "10:05")
    )

    r.commit(
        "ren", at(3, "18:22"), "new tagline", {"docs/index.md": final("docs/index.md")}
    )
    r.commit(
        "ren",
        at(1, "11:05"),
        "move repo to GitCafe",
        {
            "docs/.vitepress/config.mjs": final("docs/.vitepress/config.mjs"),
            "README.md": final("README.md"),
        },
    )

    print(
        r.git(
            "log",
            "--all",
            "--graph",
            "--format=%h %ad %an: %s",
            "--date=format:%m-%d %H:%M",
        )
    )
    print(r.git("branch"))
    # main must be src/docs exactly: same files (src/docs' .gitignore applies) and same contents.
    tracked = r.git("ls-files").split()
    expected = subprocess.run(
        [
            "git",
            "-C",
            str(DOCS),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            ".",
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    assert sorted(tracked) == sorted(expected), (
        f"main's files differ from src/docs: {set(tracked) ^ set(expected)}"
    )
    for name in tracked:
        assert (r.path / name).read_text() == final(name), (
            f"main's {name} differs from src/docs"
        )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("dir")
    parser.add_argument("key_id")
    parser.add_argument("app_key")
    parser.add_argument(
        "--email-domain",
        default="tessera.cyberh4ts.com",
        help="a domain we control: invented addresses elsewhere could belong to real people",
    )
    args = parser.parse_args()
    build(args.dir, args.key_id, args.app_key, args.email_domain)


if __name__ == "__main__":
    main()
