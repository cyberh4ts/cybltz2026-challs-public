# Needle in a Directory Writeup

## Overview

`chall.zip` is a maze of nested, password-protected zip archives. Every folder and file in the original directory tree was zipped and encrypted with its own password, all drawn from one common wordlist. The real flag sits in one file near the bottom of the tree, surrounded by files full of decoy flags. One branch is a zip bomb.

Cracking and extracting each archive by hand is impractical given how many there are. The intended solve is a script that loops crack → extract → recurse.

## Prerequisites

- John the Ripper with `zip2john`
- `rockyou.txt` (no wordlist is supplied; hint 1 points at John, and rockyou is the usual first try)

## Cracking the outer archive

Listing the archive works without a password and already shows the shape of the problem:

```
$ unzip -l chall.zip
  Length      Date    Time    Name
---------  ---------- -----   ----
      353  2026-10-03 06:09   cavghyzq.txt.zip
      351  2026-10-03 06:09   jbcofmef.txt.zip
      357  2026-10-03 06:09   zbsjhotr.txt.zip
  8336861  2026-10-03 06:09   totally_normal_file.zip.zip
     5219  2026-10-03 06:09   ymhpfjwm.zip
     5763  2026-10-03 06:09   zwpcqvmv.zip
---------                     -------
  8348904                     6 files
```

Hash it and run John with rockyou:

```
$ zip2john chall.zip > hash.txt
$ john --wordlist=rockyou.txt hash.txt
$ john --show hash.txt
chall.zip:beautiful::chall.zip:jbcofmef.txt.zip, cavghyzq.txt.zip, zbsjhotr.txt.zip, ymhpfjwm.zip, zwpcqvmv.zip, totally_normal_file.zip.zip:chall.zip
```

Then extract with that password:

```
$ unzip -P beautiful chall.zip -d extracted
```

## The zip bomb

`totally_normal_file.zip.zip` is 8 MB compressed but expands to 8 GiB. Before extracting any nested archive, check its uncompressed size (`unzip -l`, or `ZipInfo.file_size` in Python) and skip anything absurd.

## Recursing

Every other entry is another encrypted zip with a different password from the same wordlist (hint 2). Repeat the same crack and extract on each one until only plain text files remain.

## Picking the real flag

Grepping the extracted tree for the flag format finds 16 flag-shaped strings, and 15 of them are decoys:

```
$ grep -rho "CYBLTZ2026{[^}]*}" extracted | sort | uniq -c
      5 CYBLTZ2026{almost_but_no}
      3 CYBLTZ2026{decoy_decoy_decoy}
      2 CYBLTZ2026{fake_flag_here}
      3 CYBLTZ2026{keep_looking}
      2 CYBLTZ2026{N0T_TH3_FLAG!!!}
      1 CYBLTZ2026{z1p_b0mbs_R_SC4ry}
```

The decoys name themselves. The odd one out appears once, in the only `notes_*.txt` file (`zwpcqvmv/btaoccgx/notes_lkhe.txt`).

## Flag

```
CYBLTZ2026{z1p_b0mbs_R_SC4ry}
```

## Solve script

`solve.py` does the whole crack → extract → recurse loop with `zip2john`/`john`, skips any archive that would extract to more than 500 MB, and prints every flag-shaped string with its path. With the full rockyou list it finishes in about 12 seconds:

```
python3 solve.py --zip chall.zip --passwords rockyou.txt --out extracted
```

Add `--verbose` to see the `zip2john`/`john` output for each archive.
