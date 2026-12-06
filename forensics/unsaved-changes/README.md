# Unsaved Changes

An easy forensics challenge on a Windows 11 artifact. The "groupmate" typed the flag into Notepad, deleted it, and never saved, so the open tab only shows `buy milo`. Windows 11 Notepad restores tabs after a restart, and to do that it writes every unsaved edit to a TabState file as a small record: cursor position, characters deleted, characters added. Until Notepad is closed or the tab is saved, those records are kept, so the deleted flag can be replayed from them ([ogmini's research](https://github.com/ogmini/Notepad-State-Library), [DFIR Review](https://dfir.pubpub.org/pub/wmhy8t6v)).

Huntress CTF 2025 had a TabState challenge where the flag sat in the tab's saved text. Here the visible text is harmless and the flag only exists in the edit records. It was typed with a typo fixed and one character added after a cursor jump, so reading the added characters in file order gives a wrong flag, and `strings` finds nothing because every character is its own record.

## Challenge Description

- Category: Forensics
- Difficulty: Easy
- Author: @commit2main
- Files: `distrib/triage.zip` (about 630 KB): a trimmed copy of `C:\Users\john`, taken from a shadow copy while Notepad was still open; contents listed below

> my groupmate swears he NEVER writes passwords down. we grabbed a live triage of his laptop while he was at lunch. let's do an impromptu investigation shall we?

Everything in the zip came from real use of the VM:

- `AppData/Local/Packages/Microsoft.WindowsNotepad_8wekyb3d8bbwe/LocalState/TabState/` and `WindowState/`: Notepad's tab and window state (the one that matters)
- `AppData/Local/Packages/Microsoft.WindowsNotepad_8wekyb3d8bbwe/Settings/settings.dat`: Notepad's settings hive
- `AppData/Local/Microsoft/Edge/User Data/Default/`: `History` (18 URLs: Flask and database revision, milo prices, internship cover letters, and in the middle a search for `does notepad save unsaved tabs windows 11` plus the Super User answer that names the TabState folder), `Top Sites`, `Favicons`, `Shortcuts`
- `AppData/Roaming/Microsoft/Windows/PowerShell/PSReadLine/ConsoleHost_history.txt`: a few commands from working on a Flask project
- `AppData/Local/Microsoft/Windows/Explorer/thumbcache_*.db`: Explorer's thumbnail cache, from browsing Pictures and Downloads
- `Documents/`, `Desktop/`, `Downloads/`, `Pictures/`: notes, a budget, a cover letter draft, a starter-code zip, a few photos

## How It Works

The flag never appears as text anywhere in the triage. The only TabState tab (`92f65b6d-c146-489e-a2dc-286e96987c66.bin`) has empty saved content and 37 unsaved-buffer chunks, each holding a cursor position, a count of deleted characters, the added characters (UTF-16LE) and a CRC32. Replaying the chunks in order, using the positions, rebuilds the deleted line `CYBLTZ2026{...}`; the Edge history search about Notepad's unsaved tabs points players to the folder.

## Intended Solve

1. Look through the triage; Edge's `History` shows a search for `does notepad save unsaved tabs windows 11` and the Super User answer naming the `TabState` folder.
2. Open Notepad's `TabState` folder and find that `strings` shows nothing, because every typed character is its own edit record.
3. Parse the unsaved-buffer chunks (ogmini's `WindowsNotepadParser.exe` or a small script) and replay them by position to get the flag; reading the added characters in file order gives a wrong flag.

Full writeup: [sol/README.md](sol/README.md).

## Rebuilding the Handout

`src/record.sh` drives a real Windows 11 Pro VM (build 26200, Notepad 11.2501.31.0) through `winvm`, a small wrapper around [dockur/windows](https://github.com/dockur/windows) that isn't part of this repository, using a separate VM folder: `WINVM_DIR=~/vms/windows11 src/record.sh`. It takes about 10 minutes and reads the flag from `challenge.yml`:

1. Restores the VM's clean `base` snapshot, sets its clock from the host (a restored VM's clock is hours off, which would date the session before the Windows install), and writes the user's files (and a small `C:\Projects\flask-app`, which isn't in the handout).
2. Opens 14 pages in Edge, then closes it so its databases are complete, and opens Pictures and Downloads in Explorer to fill the thumbnail cache.
3. Types a few commands into PowerShell so PSReadLine records them.
4. Starts Notepad once to dismiss its first-run tip, then starts it again and types over VNC, one key at a time: `buy milo`, Enter, the flag without its first `0` and with an `x` typo removed by Backspace, then Home and arrow keys to put the `0` back. Then it deletes the flag line, leaving `buy milo`. It checks the text through UI Automation after each step.
5. With Notepad still open, makes a shadow copy and copies the files above out of it (Notepad keeps `settings.dat` locked), renaming the user folder from the VM's `Docker` to `john`. It copies with robocopy, which keeps timestamps and skips the hidden `My Pictures`-style junctions in Documents, and zips inside the VM so the zip keeps them too (with the read-only flag Windows puts on Documents and similar folders cleared first, so they unzip writable).
6. Fails if `docker` (any case: the VM's hostname is `DOCKERW-...`), `winvm`, the flag body, or its first 8 characters appear anywhere in the files as ASCII or UTF-16, and checks that `sol/solve.py` recovers the flag. Then writes `distrib/triage.zip`.

Things the script works around, in case they bite on a rebuild: the VM's pointer counts as touch, so the touch keyboard pops up whenever a text field gets focus, and it eats keys (the script turns it off); the first-run tip also eats keys and hides the text from UI Automation; and VNC typing doesn't press Shift, so shifted symbols such as `{`, `_` and `:` are sent as key chords. Windows also tends to reboot for updates mid-recording on this image and then open Settings; `winvm` waits out the reboot, and the script closes Settings and checks Notepad has the focus before typing. Every run starts from the `base` snapshot, so after a failure just run it again. Newer Notepad builds with Markdown formatting don't write edit records for formatted tabs, so check the Notepad version before re-recording on a newer image.

## Layout

- `distrib/triage.zip`: the handout
- `src/record.sh`: records the handout on a Windows 11 VM and checks it
- `sol/solve.py`: replays the TabState edit records
- `sol/README.md`: the writeup

## Deployment

Nothing to deploy: the handout is a static file served by CTFd.

To check the handout before the event:

```sh
mkdir handout && bsdtar -xf distrib/triage.zip -C handout
python3 sol/solve.py handout/C/Users/john/AppData/Local/Packages/Microsoft.WindowsNotepad_8wekyb3d8bbwe/LocalState/TabState
```

The `longest version` line shows the flag.

## Flag Configuration

The flag only exists in the TabState edit records. To change it, edit `challenge.yml` and re-record. The flag body needs at least one `0`, which the script uses for the cursor jump.
