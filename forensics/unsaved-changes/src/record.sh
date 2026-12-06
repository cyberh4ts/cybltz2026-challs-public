#!/usr/bin/env bash
# Records the handout on a real Windows 11 VM (dockur/windows, driven by `winvm`; see
# ../README.md): some ordinary use (files, Edge, PowerShell, Explorer), then the Notepad
# session with the flag typed and deleted, then a live "triage" copy taken while Notepad
# is still open. Writes
# distrib/triage.zip and checks that sol/solve.py recovers the flag from it.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(dirname "$HERE")
FLAG=$(sed -n 's/^  - \(CYBLTZ2026{.*}\)$/\1/p' "$ROOT/challenge.yml")
[[ $FLAG =~ ^CYBLTZ2026\{([0-9A-Za-z_]+)\}$ ]] || { echo "unexpected flag format: $FLAG" >&2; exit 1; }
INNER=${BASH_REMATCH[1]}
# winvm defaults to ~/vms/windows, another project's VM; restoring its snapshot would wipe it.
: "${WINVM_DIR:?set WINVM_DIR to the Windows 11 VM folder, e.g. WINVM_DIR=~/vms/windows11}"
VM_USER=Docker   # winvm's login; renamed in the handout
HANDOUT_USER=john
WORK=$(mktemp -d)
trap 'chmod -R u+w "$WORK"; rm -rf "$WORK"' EXIT

# One key per call, a little apart: Notepad drops keys that arrive in a burst while it is
# still settling after launch. VNC typing doesn't press Shift for symbols (US layout), so
# those are sent as chords.
declare -A SHIFTED=(['{']='[' ['}']=']' ['_']=minus [':']=';' ['"']="'" ['(']=9 [')']=0
  ['!']=1 ['@']=2 ['#']=3 ['$']=4 ['%']=5 ['^']=6 ['&']=7 ['*']=8 ['+']='=' ['|']='\'
  ['<']=',' ['>']='.' ['?']='/' ['~']='`')
type_text() {
  local s=$1 c
  for ((i = 0; i < ${#s}; i++)); do
    c=${s:i:1}
    if [[ -n ${SHIFTED[$c]:-} ]]; then
      winvm key "shift+${SHIFTED[$c]}"
    elif [[ $c == ' ' ]]; then
      winvm key space
    else
      winvm type "$c"
    fi
    sleep 0.2
  done
}

winvm snapshot restore base
winvm up >/dev/null # restore only restarts a VM that was already running
winvm wait 600 >/dev/null
# The restored VM's clock is hours off, which would date the session before files from the
# Windows install. Set it from the host's real time.
winvm run "Set-Date ([DateTimeOffset]::FromUnixTimeMilliseconds($(date +%s%3N)).LocalDateTime) | Out-Null"

echo "user files"
winvm run '$ErrorActionPreference = "Stop"
$h = $env:USERPROFILE
function Put($path, $text) {
  New-Item -ItemType Directory -Force (Split-Path $path) | Out-Null
  Set-Content $path $text
}
Put "$h\Documents\group project roles.txt" "me - backend + db`r`nwei ling - frontend`r`naris - report + slides`r`nkai - testing (pls actually test this time)"
Put "$h\Documents\todo.txt" "submit lab 5 by fri`r`nreturn library book`r`ncall grandma sunday`r`nrenew phone plan"
Put "$h\Documents\budget nov.csv" "date,item,amount`r`n2026-11-02,grab,14.20`r`n2026-11-03,canteen,5.50`r`n2026-11-07,shopee - keyboard,39.90`r`n2026-11-15,movie,13.00`r`n2026-11-21,canteen,4.80`r`n2026-11-28,milo 1kg,11.95"
Put "$h\Documents\notes\week 11 - indexing.md" "# week 11 - indexing`r`n`r`n- b+ tree, leaf nodes linked`r`n- composite index: order of columns matters (leftmost prefix)`r`n- covering index = no table lookup`r`n- ask prof: does the optimiser ever ignore an index on purpose?"
Put "$h\Documents\notes\week 12 - transactions.md" "# week 12 - transactions`r`n`r`n- ACID`r`n- isolation levels: read uncommitted < read committed < repeatable read < serializable`r`n- dirty read vs non-repeatable read vs phantom"
Put "$h\Documents\cover letter draft.txt" "Dear Hiring Manager,`r`n`r`nI am writing to apply for the Software Engineering Intern position. I am a second-year student with experience building web applications in Python and Flask...`r`n`r`n(finish this before 15 dec!!)"
Put "$h\Desktop\project meeting.txt" "group meeting thurs 8pm`r`ndiscord voice channel`r`nagenda: login flow, db schema, who does slides"
New-Item -ItemType Directory -Force C:\Projects\flask-app\templates | Out-Null
Set-Content C:\Projects\flask-app\app.py "from flask import Flask, render_template`r`n`r`napp = Flask(__name__)`r`n`r`n@app.route(`"/`")`r`ndef index():`r`n    return render_template(`"index.html`")"
Set-Content C:\Projects\flask-app\requirements.txt "flask`r`nbcrypt"
Set-Content C:\Projects\flask-app\templates\index.html "<h1>hello</h1>"
Compress-Archive -Force C:\Projects\flask-app\* "$h\Downloads\lab5_starter.zip"
Copy-Item C:\Windows\Web\Screen\img105.jpg "$h\Downloads\IMG_2041.jpg"
Copy-Item C:\Windows\Web\Wallpaper\Spotlight\img50.jpg "$h\Pictures\IMG_2039.jpg"
Copy-Item C:\Windows\Web\4K\Wallpaper\Windows\img19_1920x1200.jpg "$h\Pictures\wallpaper.jpg"'

echo "edge session"
# Edge needs to run in the desktop session, hence drun.
for url in 'https://www.bing.com/search?q=flask+login+tutorial' \
  'https://flask.palletsprojects.com/en/stable/quickstart/' \
  'https://www.bing.com/search?q=flask+bcrypt+hash+password' \
  'https://pypi.org/project/bcrypt/' \
  'https://www.youtube.com/results?search_query=b%2B+tree+explained' \
  'https://www.bing.com/search?q=composite+index+leftmost+prefix' \
  'https://www.bing.com/search?q=milo+1kg+price+fairprice' \
  'https://www.fairprice.com.sg/search?query=milo' \
  'https://www.bing.com/search?q=does+notepad+save+unsaved+tabs+windows+11' \
  'https://superuser.com/questions/1856217/where-are-notepad-temp-unsaved-txt-files-located' \
  'https://www.bing.com/search?q=how+to+turn+off+notepad+autosave' \
  'https://github.com/trending/python' \
  'https://www.reddit.com/r/singapore/' \
  'https://www.bing.com/search?q=software+engineering+internship+cover+letter+example'; do
  winvm drun "Start-Process msedge '$url'" >/dev/null
  sleep 10
done
# Close Edge's windows so it flushes its databases; kill only what startup boost leaves.
winvm drun 'Get-Process msedge -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0 |
  ForEach-Object { [void]$_.CloseMainWindow() }
Wait-Until { -not (Get-Process msedge -ErrorAction SilentlyContinue | Where-Object MainWindowHandle -ne 0) } 20 | Out-Null
Start-Sleep 5
Get-Process msedge -ErrorAction SilentlyContinue | Stop-Process -Force' >/dev/null

echo "explorer"
winvm drun 'Start-Process explorer "$env:USERPROFILE\Pictures"; Start-Sleep 4; Start-Process explorer "$env:USERPROFILE\Downloads"; Start-Sleep 4' >/dev/null
winvm close Pictures >/dev/null 2>&1 || true
winvm close Downloads >/dev/null 2>&1 || true

# The VM's pointer counts as touch, so the touch keyboard pops up when a text field gets
# focus, and it eats keys.
winvm run '$k = "HKCU:\Software\Microsoft\TabletTip\1.7"
New-Item -Force $k | Out-Null
Set-ItemProperty $k TouchKeyboardTapInvoke 0 -Type DWord
Set-ItemProperty $k EnableDesktopModeAutoInvoke 0 -Type DWord
Get-Process TabTip, TextInputHost -ErrorAction SilentlyContinue | Stop-Process -Force' >/dev/null

echo "powershell session"
# PSReadLine writes each command to ConsoleHost_history.txt as it runs.
commands=('cd C:\Projects\flask-app' 'python -m venv .venv' 'git status' 'python --version'
  'pip install -r requirements.txt' 'python app.py' 'ipconfig /flushdns' 'exit')
winvm start powershell >/dev/null 2>&1 || true
winvm waitwin PowerShell 30 >/dev/null
sleep 3
for cmd in "${commands[@]}"; do
  type_text "$cmd"
  winvm key enter
  sleep 3
done
history=$(winvm run 'Get-Content "$env:APPDATA\Microsoft\Windows\PowerShell\PSReadLine\ConsoleHost_history.txt"' | tr -d '\r')
# The closing "exit" may not be written yet, so check the commands before it.
[[ $history == "$(printf '%s\n' "${commands[@]:0:${#commands[@]}-1}")"* ]] || { echo "PowerShell history is not as typed:" >&2; echo "$history" >&2; exit 1; }

echo "notepad session"
# Notepad's first launch shows a "Notepad automatically saves your progress" tip that eats
# keys and hides the text from UI Automation. It can come back on the next launch too.
dismiss_tip() {
  if winvm waitfor 'Got it' notepad "$1" >/dev/null 2>&1; then winvm press 'Got it' notepad >/dev/null; fi
}
notepad_text() { winvm text '' notepad | tr -d '\r'; }
# Windows sometimes reboots for updates mid-recording and opens Settings afterwards, which
# would take the keystrokes meant for Notepad.
notepad_focused() {
  [[ $(winvm focus) == Notepad* ]] || { echo "Notepad lost focus to: $(winvm focus)" >&2; exit 1; }
}
winvm run 'Get-Process SystemSettings -ErrorAction SilentlyContinue | Stop-Process -Force' >/dev/null
winvm start notepad >/dev/null
dismiss_tip 30
sleep 3
winvm close notepad >/dev/null
sleep 3
winvm start notepad >/dev/null
dismiss_tip 15
sleep 3
notepad_focused
type_text 'buy milo'
winvm key enter
sleep 1
[[ $(notepad_text) == 'buy milo'* ]] || { echo "first line typed wrong" >&2; exit 1; }
# Type the flag with one typo fixed by Backspace, leave out the first "0" and put it back
# by moving the cursor, so the chunks are not the flag in order.
prefix="CYBLTZ2026{${INNER%%0*}"
[[ $prefix != "CYBLTZ2026{$INNER" ]] || { echo "the flag needs a 0 for the cursor jump" >&2; exit 1; }
typed="$prefix${INNER#*0}}"
half=$((${#typed} * 3 / 4))
notepad_focused
type_text "${typed:0:half}"
type_text x
winvm key bsp
type_text "${typed:half}"
# shellcheck disable=SC2046 # one word per key press
winvm key home $(printf 'right %.0s' $(seq ${#prefix}))
type_text 0
sleep 2
[[ $(notepad_text) == "buy milo"*"$FLAG" ]] || { echo "notepad text is not as expected" >&2; exit 1; }
winvm key home shift+end del bsp
sleep 2
[[ $(notepad_text) == 'buy milo' ]] || { echo "flag line not deleted" >&2; exit 1; }
sleep 20

echo "live triage while notepad is open"
# Notepad keeps settings.dat open, so copy from a shadow copy, as triage tools do. robocopy
# keeps timestamps and /XJ skips the hidden "My Pictures"-style junctions in Documents.
winvm run '$ErrorActionPreference = "Stop"
Remove-Item C:\triage, C:\triage.zip -Recurse -Force -ErrorAction SilentlyContinue
$id = (Get-WmiObject -List Win32_ShadowCopy).Create("C:\", "ClientAccessible").ShadowID
$shadow = Get-WmiObject Win32_ShadowCopy | Where-Object ID -eq $id
cmd /c mklink /d C:\vss "$($shadow.DeviceObject)\" | Out-Null
$h = "C:\vss\Users\'$VM_USER'"
$out = "C:\triage\C\Users\'$HANDOUT_USER'"
$np = "AppData\Local\Packages\Microsoft.WindowsNotepad_8wekyb3d8bbwe"
$edge = "AppData\Local\Microsoft\Edge\User Data\Default"
# folder, then file names or patterns (none: the whole folder)
$items = @(
  @("Documents"), @("Downloads"), @("Pictures"), @("Desktop", "project meeting.txt"),
  @("$np\LocalState\TabState"), @("$np\LocalState\WindowState"), @("$np\Settings", "settings.dat"),
  @($edge, "History", "Top Sites", "Favicons", "Shortcuts"),
  @("AppData\Roaming\Microsoft\Windows\PowerShell\PSReadLine", "ConsoleHost_history.txt"),
  @("AppData\Local\Microsoft\Windows\Explorer", "thumbcache_*.db"))
foreach ($i in $items) {
  $files = @($i | Select-Object -Skip 1)
  $flags = @(if (-not $files) { "/E" })
  robocopy (Join-Path $h $i[0]) (Join-Path $out $i[0]) @files @flags /XJ /COPY:DAT /DCOPY:T /R:0 /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "robocopy failed on $($i[0]): $LASTEXITCODE" }
}
cmd /c rmdir C:\vss
$shadow.Delete()
# Windows marks Documents, Pictures and so on read-only, which unzips as unwritable folders.
attrib -R /S /D C:\triage\*
Get-ChildItem -Recurse -File C:\triage | ForEach-Object { "{0,8} {1}" -f $_.Length, $_.FullName.Substring(11) }
tar.exe -a -cf C:\triage.zip -C C:\triage C'
winvm get C:/triage.zip "$WORK/triage.zip" >/dev/null
winvm close notepad >/dev/null 2>&1 || true
mkdir "$WORK/x"
bsdtar -xf "$WORK/triage.zip" -C "$WORK/x"

# The handout must not name the VM user (the hostname is DOCKERW-...) or contain the flag
# as text, ASCII or UTF-16LE (each character followed by a NUL byte), in file names or contents.
for needle in "$VM_USER" winvm "${INNER:0:8}"; do
  if find "$WORK/x" -iname "*$needle*" | grep . || grep -rlaiF "$needle" "$WORK/x" || grep -rlaiP "$(sed 's/./&\\x00/g' <<<"$needle")" "$WORK/x"; then
    echo "found '$needle' in the files above" >&2
    exit 1
  fi
done
out=$(python3 -I "$ROOT/sol/solve.py" "$WORK/x/C/Users/$HANDOUT_USER/AppData/Local/Packages/Microsoft.WindowsNotepad_8wekyb3d8bbwe/LocalState/TabState")
grep -qF "$FLAG" <<<"$out" || { echo "solve.py did not recover the flag:" >&2; echo "$out" >&2; exit 1; }
mkdir -p "$ROOT/distrib"
cp "$WORK/triage.zip" "$ROOT/distrib/"
echo "solve.py recovers $FLAG; wrote $ROOT/distrib/triage.zip"
