# One More Commit Before Kopitiam Writeup

## Overview

We get a Git bundle, `kopitiam.bundle`, and a short `build_receipt.txt`. The incident note's branch was deleted, but a bundle carries a pack of objects as well as a list of refs. Taking a ref out of the list doesn't remove the commit from the pack. The receipt tells us which commit to look for.

## The receipt

```sh
cat build_receipt.txt
```

```text
overnight object receipt: d3143b8dfed6
The branch label was removed after the bundle was sealed.
```

`d3143b8dfed6` looks like an abbreviated Git object ID (12 hex characters).

## What the bundle admits to

A bundle starts with a plain-text header listing the refs it carries:

```sh
git bundle list-heads kopitiam.bundle
```

```text
9a32d4e341b83ea0becd4e9b81a02cc46368c838 refs/heads/main
9a32d4e341b83ea0becd4e9b81a02cc46368c838 HEAD
```

Only `main` is listed. Cloning it the normal way shows a boring two-commit history:

```sh
git clone -q kopitiam.bundle cloned
git -C cloned log --all --oneline
```

```text
9a32d4e publish clean status
4f13820 start overnight build
```

`d3143b8` isn't in the log, and nothing in `main` mentions a token. Running `strings` on the bundle doesn't help either, because objects in a pack are zlib-compressed.

## Unbundling into a scratch repository

`git bundle unbundle` writes the whole pack into a repository's object store without creating any branches:

```sh
git init -q scratch && cd scratch
git bundle unbundle ../kopitiam.bundle
```

```text
9a32d4e341b83ea0becd4e9b81a02cc46368c838 refs/heads/main
9a32d4e341b83ea0becd4e9b81a02cc46368c838 HEAD
```

No refs exist yet, so `git fsck` lists the tips of every chain of commits that nothing points to:

```sh
git fsck --no-reflogs --unreachable
```

```text
notice: No default references
dangling commit d3143b8dfed6936c6f448dc8033f5b3f6cfb0ff9
dangling commit 9a32d4e341b83ea0becd4e9b81a02cc46368c838
```

`9a32d4e` is `main`. The other one starts with the ID from the receipt.

## Reading the lost commit

```sh
git cat-file -t d3143b8dfed6
git log --oneline d3143b8dfed6
git ls-tree -r --name-only d3143b8dfed6
```

```text
commit
d3143b8 record incident note before kopi
4b4b94f draft incident note before supervisor seal
4f13820 start overnight build
README.md
incident_note.txt
```

So the deleted `incident-note` branch had two commits on top of `start overnight build`. Reading the note at the receipt's commit:

```sh
git show d3143b8dfed6:incident_note.txt
```

```text
Build 7319 recovered token: CYBLTZ2026{r3fL0g_b3f0r3_br34kf457}
```

If you dump every object (for example with `git cat-file --batch-all-objects --batch`), you'll also find the earlier draft. That one has a placeholder, and the receipt points at the commit after it:

```sh
git show d3143b8dfed6^:incident_note.txt
```

```text
Build 7319 recovered token: PENDING-SUPERVISOR-SEAL
Status: draft; do not publish this receipt.
```

## Flag

```text
CYBLTZ2026{r3fL0g_b3f0r3_br34kf457}
```
