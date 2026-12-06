# Unsaved Changes Writeup

## Overview

We get `triage.zip`, a partial copy of the user folder `C:\Users\john`, taken while he was at lunch with his laptop still on. The claim to check is that he never writes passwords down, and the description doesn't say where to look.

Windows 11 Notepad reopens your tabs after a restart, including tabs you never saved. To do that it writes each tab to a file under `AppData\Local\Packages\Microsoft.WindowsNotepad_8wekyb3d8bbwe\LocalState\TabState`, and while Notepad is open it also writes every edit you make, keystroke by keystroke. Nothing typed into an unsaved tab is really gone until Notepad is closed.

## Finding the artifact

The triage is a slice of a student's profile: notes, a budget, a cover letter draft, PowerShell history from a Flask project, Explorer's thumbnail cache and Edge's databases. Nothing in the documents is interesting. Edge's `History` is an SQLite database:

```console
$ sqlite3 'History' "select url from urls order by last_visit_time"
https://www.bing.com/search?q=flask+login+tutorial
...
https://www.bing.com/search?q=milo+1kg+price+fairprice
https://www.fairprice.com.sg/search?query=milo
https://www.bing.com/search?q=does+notepad+save+unsaved+tabs+windows+11
https://superuser.com/questions/1856217/where-are-notepad-temp-unsaved-txt-files-located
https://www.bing.com/search?q=how+to+turn+off+notepad+autosave
...
```

He was worried about exactly this. The Super User answer points at the `TabState` folder, which is in the triage:

```console
$ ls TabState
92f65b6d-...-286e96987c66.0.bin  92f65b6d-...-286e96987c66.1.bin  92f65b6d-...-286e96987c66.bin
```

`.0.bin` holds small state such as the cursor position, and `.1.bin` is empty here. The tab itself is the plain GUID `.bin`.

## Why strings finds nothing

```console
$ strings -el 92f65b6d-c146-489e-a2dc-286e96987c66.bin
$
```

The tab's saved text is empty, and the file is mostly binary. ogmini's research ([Notepad-State-Library](https://github.com/ogmini/Notepad-State-Library), also published as [_Is that Windows Notepad window really empty?_](https://dfir.pubpub.org/pub/wmhy8t6v)) documents the format. After a header with the saved content comes a list of "unsaved buffer chunks", one per edit:

| Field              | Type                |
| ------------------ | ------------------- |
| cursor position    | unsigned LEB128     |
| characters deleted | unsigned LEB128     |
| characters added   | unsigned LEB128     |
| added characters   | UTF-16LE            |
| CRC32 of the chunk | 4 bytes, big-endian |

Typing one letter is one chunk, so every character is separated from the next by about seven bytes of numbers and checksum. That's why `strings` can't see a run of text. For example, the first chunk is `00 00 01 62 00` plus a CRC: at position 0, delete nothing, add one character, `b`.

## Replaying the edits

Either use ogmini's `WindowsNotepadParser.exe` (`-t <TabState folder> -o <out>`), which writes a CSV row per chunk, or parse the chunks yourself. [`solve.py`](solve.py) parses the format and applies each chunk in order: cut `deleted` characters at `position`, then insert the added text there.

```console
$ python3 solve.py TabState
92f65b6d-...-286e96987c66.bin: unsaved tab, saved content '', 37 unsaved chunks
    1 at   0 -0 +'b'      -> 'b'
  ...
    9 at   8 -0 +'\r'     -> 'buy milo\n'
   10 at   9 -0 +'C'      -> 'buy milo\nC'
  ...
   22 at  21 -0 +'t'      -> 'buy milo\nCYBLTZ2026{nt'
  ...
   27 at  26 -0 +'x'      -> 'buy milo\nCYBLTZ2026{nt_s0_x'
   28 at  26 -1 +''       -> 'buy milo\nCYBLTZ2026{nt_s0_'
  ...
   34 at  31 -0 +'}'      -> 'buy milo\nCYBLTZ2026{nt_s0_cL34n}'
   35 at  21 -0 +'0'      -> 'buy milo\nCYBLTZ2026{n0t_s0_cL34n}'
   36 at   9 -24 +''       -> 'buy milo\n'
   37 at   8 -1 +''       -> 'buy milo'
  longest version: 'buy milo\nCYBLTZ2026{n0t_s0_cL34n}'
  as it looks now: 'buy milo'
```

The replay shows what he did. He typed the flag on a second line and fixed a typo (chunks 27 and 28). He noticed he had missed a character and went back to insert the `0` after `n` (chunk 35, at position 21). Then he selected the line and deleted all 24 characters, plus the line break (chunks 36 and 37).

Just reading the added characters in file order gives `CYBLTZ2026{nt_s0_xcL34n}0`. That's the reason to replay using the positions rather than concatenate.

## Takeaways

- Windows 11 Notepad's TabState is a keylogger for unsaved tabs while Notepad is open. Deleting text doesn't remove the record of typing it.
- Closing Notepad or saving the tab merges the edits into the saved content and drops the history, which is why live triage (collecting from a running machine before shutting it down) matters here.

## Flag

```text
CYBLTZ2026{n0t_s0_cL34n}
```

## Solve Script

[`solve.py`](solve.py) replays every TabState file's edit records and prints each step, the longest version of the text and how it looks now. Point it at the `TabState` folder from the unpacked triage:

```sh
mkdir handout && bsdtar -xf distrib/triage.zip -C handout
python3 sol/solve.py handout/C/Users/john/AppData/Local/Packages/Microsoft.WindowsNotepad_8wekyb3d8bbwe/LocalState/TabState
```

The `longest version` line shows the flag.
