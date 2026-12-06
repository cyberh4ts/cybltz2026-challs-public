# Writing a Challenge

Every challenge lives in `<category>/<slug>/` and follows the layout below. Copy the closest finals challenge as a starting point: `crypto/tessera` for a hosted web service, `pwn/baby-shellcode` for a TCP pwn service, `forensics/unsaved-changes` for a static handout.

## Recommended Scoring Values

Set these values in each `challenge.yml` (we're estimating ~60 active teams):

```yaml
value: 500
type: dynamic
extra:
  initial: 500
  decay: 40
  minimum: 50
hints:
  - content: Your hint here
    cost: 10
```

Example challenge value as solves accumulate:

| Solves |   0 |  10 |  20 |  30 | 40+ |
| ------ | --: | --: | --: | --: | --: |
| Points | 500 | 472 | 388 | 247 |  50 |

## Finals Scoring Values

Finals challenges use these values instead of the ones above. They are tiered by difficulty. Tag each one with its tier (`tags`) and set the matching values in `challenge.yml`. There are 15 teams in the finals, so `decay` is 15 and a challenge only falls to half its starting value, and only once nearly every team has solved it:

| Tier   | `initial` | `decay` | `minimum` |
| ------ | --------: | ------: | --------: |
| Easy   |       100 |      15 |        50 |
| Medium |       300 |      15 |       150 |
| Hard   |       500 |      15 |       250 |

```yaml
value: 500
type: dynamic
extra:
  initial: 500
  decay: 15
  minimum: 250
tags:
  - hard
hints:
  - content: Your hint here
    cost: 60
```

Price each hint as a share of the challenge's value once all 15 teams have solved it (the last column of the table below), not of `initial`. CTFd re-scores every solver to the challenge's current value, and the teams buying hints are rarely the early solvers, so that floor is closer to what a hinted solve is really worth. Pricing against it also keeps a challenge's hints together cheaper than the challenge, so a team that buys every hint and then solves still gains points.

Set the share by how much the hint gives away, judged against the description and handout rather than against the other hints, and round up to a multiple of 5:

| Hint reveals                                                                                                    | Share of floor | Easy (57) | Medium (170) | Hard (283) |
| --------------------------------------------------------------------------------------------------------------- | -------------: | --------: | -----------: | ---------: |
| Nudge: points at the right area, the solver still has to find the bug or technique                              |            20% |        15 |           35 |         60 |
| Technique: names the bug, method or key artifact                                                                |            35% |        20 |           60 |        100 |
| Walkthrough: links a writeup of the exploit, names a tool that does the solve, or hands over the decisive trick |            50% |        30 |           85 |        145 |

Challenge value as solves accumulate:

| Solves |   1 |   3 |   5 |   8 |  10 |  12 |  15 |
| ------ | --: | --: | --: | --: | --: | --: | --: |
| Easy   | 100 | 100 |  97 |  90 |  82 |  74 |  57 |
| Medium | 300 | 298 | 290 | 268 | 246 | 220 | 170 |
| Hard   | 500 | 496 | 483 | 446 | 410 | 366 | 283 |

## Directory Layout

```text
<category>/<slug>/
├── challenge.yml
├── README.md            organiser notes (players never see this)
├── compose.yaml         hosted challenges only
├── distrib/             files handed to players
├── sol/                 writeup (README.md) and solve script
└── src/                 everything needed to build the challenge, including the Dockerfile
```

## challenge.yml

Keys go in this order, and keys with no value (`files`, `hints`) are left out rather than written as `[]`. Use block style only (no `[...]` or `{...}`) with two-space indents and no comments. `description` and every hint `content` always use `|-`, with each Markdown paragraph on one line. Other values stay unquoted unless YAML needs quotes, and then use double quotes. `version` is always the string `"0.1"`. `attribution` is `Created by @<author>`.

```yaml
name: Challenge Name
author: john_doe
category: Misc
attribution: Created by @john_doe
description: |-
  First paragraph, on one line however long it gets.

  Second paragraph.

  `http://<CHALLENGE_HOST>:22000`
value: 300
type: dynamic
extra:
  initial: 300
  decay: 15
  minimum: 150
state: hidden
flags:
  - CYBLTZ2026{example}
files:
  - distrib/handout.zip
hints:
  - content: |-
      Did you know you can send images over amateur radio?
    cost: 35
tags:
  - medium
version: "0.1"
```

CTFd renders descriptions and hints as Markdown, so a blank line starts a new paragraph and a single line break shows as a space. Hosted challenges end the description with the endpoint in its own paragraph, in backticks: `` `http://<CHALLENGE_HOST>:<port>` `` for HTTP, `` `nc <CHALLENGE_HOST> <port>` `` for raw TCP. The backticks keep CTFd from treating `<CHALLENGE_HOST>` as an HTML tag. Replace the placeholder with the public host before release (see [PORTS.md](PORTS.md)).

## README.md

The README is for organisers. Use these sections, in this order, with these names. Add challenge-specific sections such as `## Design Notes`, `## Shortcuts Considered` or `## Rebuilding the Handout` after `## Intended Solve`. Write each paragraph and list item on one line.

````markdown
# Challenge Name

One to three paragraphs: what the challenge is and the core bug or idea.

## Challenge Description

- Category: Crypto
- Difficulty: Medium
- Author: @john_doe
- Files: `distrib/handout.zip` (what it contains)

> The description from challenge.yml, word for word, including the endpoint.

## How It Works

How the challenge is built and where the vulnerability or trick is.

## Intended Solve

1. Short numbered steps.

Full writeup: [sol/README.md](sol/README.md).

## Layout

- `src/app.py`: what it is
- `sol/solve.py`: the solver

## Deployment

For hosted challenges, how to start the service locally and check it with the solver:

```sh
docker compose up --build --wait
python3 sol/solve.py 127.0.0.1 22000
```

For physical or offline challenges, the setup steps. For static handouts, how to rebuild the handout, or "Nothing to deploy."

## Flag Configuration

Every place the flag lives, and what to change to rotate it.
````

`Files:` is "None" when nothing is handed out. Hints and the author's name are not repeated in other sections, because `challenge.yml` holds them.

## Writeup (sol/README.md)

The body is up to the author. Frame it with:

- `# <Challenge Name> Writeup` as the title
- `## Overview` first
- `## Flag` near the end, with the flag in a fenced code block
- `## Solve Script` last, if `sol/` has one, with the command to run it

## Dockerfile

The Dockerfile and its `.dockerignore` live in `src/`. Use a broad base tag (`python:3.14-slim`, `node:24-slim`, `ubuntu:24.04`), never `latest`. Pin by digest only when players depend on the exact image contents (for example a pwn challenge that uses the image's own libc). Files stay root-owned (the `COPY` default), so the app can read but not modify them. The app runs as the `ctf` user (UID 10001) from `/app`, with an exec-form `CMD`. Install Python dependencies from a pinned `src/requirements.txt`, and `COPY` files by name rather than `COPY . .`. Never bake the flag into the image; the Compose file provides it at runtime (see below). Group the instructions with blank lines as shown.

```dockerfile
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./
COPY static ./static

USER ctf
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "app:app"]
```

pwn services run under `socat`, which stays root so players can't kill the listener. It runs each connection as `ctf` under `timeout -s KILL`, so no process outlives its connection:

```dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends socat \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --user-group --no-create-home --shell /usr/sbin/nologin ctf

WORKDIR /app
COPY --chmod=555 main ./

EXPOSE 1337
CMD ["socat", "-d", "TCP-LISTEN:1337,reuseaddr,fork,max-children=500,backlog=1024", "EXEC:timeout -s KILL 120 /app/main,su=ctf,stderr"]
```

`.dockerignore` keeps the build context to what the image needs:

```text
Dockerfile
.dockerignore
flag.txt
__pycache__/
*.pyc
```

Replace the last two lines with the language's own build output (`node_modules/` for Node).

## Compose

Each hosted challenge has one `compose.yaml` with one service named `chall`, bound to its fixed port from [PORTS.md](PORTS.md). Keep the keys in this order and keep the whole hardening block. Quote every `environment` value. Healthchecks use the block-list form, so nothing needs escaping. Resource limits and healthcheck timings are starting points: size them to the challenge without a comment. Add a comment only where a challenge departs from the template in behaviour, saying why (for example a `/tmp` that must allow exec, or a memory limit that throttles exploits on purpose).

```yaml
services:
  chall:
    build: ./src
    ports:
      - "${CHALLENGE_BIND_IP:-127.0.0.1}:22000:8080"
    environment:
      FLAG: "CYBLTZ2026{example}"
    restart: unless-stopped
    init: true
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 512
    mem_limit: 512m
    memswap_limit: 512m
    cpus: 1.0
    ulimits:
      core: 0
      nofile:
        soft: 8192
        hard: 8192
    logging:
      driver: json-file
      options:
        max-size: 10m
        max-file: "3"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=3)
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 10s
```

The app reads the flag either from a `FLAG` environment variable, as above, or from a file. For a file, add a read-only bind mount of `src/flag.txt` after `environment`:

```yaml
volumes:
  - ./src/flag.txt:/app/flag.txt:ro
```

The flag is mounted rather than copied into the image because BuildKit can reuse another challenge's `src/flag.txt` if it has the same size and modification time, even with `--no-cache`. Either way, keep it in sync with `challenge.yml`.

pwn services also need `cap_add` with `SETUID` and `SETGID` (after `cap_drop`) so `socat` can switch each connection to `ctf`, room for a process per connection (`pids_limit: 2048`, `mem_limit` and `memswap_limit` of `1g`), and a TCP healthcheck:

```yaml
healthcheck:
  test:
    - CMD
    - bash
    - -c
    - exec 3<>/dev/tcp/127.0.0.1/1337
```

## .gitattributes

Add one only when Git's defaults would break a file. Git already detects binaries (ELFs, zips, images) on its own. The usual reason is a script that must keep CRLF line endings, such as a Windows `.bat` file (`*.bat text eol=crlf`).

## Formatting

Write Markdown prose with each paragraph on one line and let the viewer wrap it. Biome checks Markdown, JSON and JavaScript formatting in CI, so run `biome ci .` before pushing.
