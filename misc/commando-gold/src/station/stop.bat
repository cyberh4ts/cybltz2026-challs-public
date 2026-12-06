@echo off
rem Stops the station: the restart loop first, then the server and the kiosk browser.
rem Matches on process name as well as command line, so this script's own PowerShell is never hit.
powershell -NoProfile -Command "$p = Get-CimInstance Win32_Process; $p | Where-Object { $_.Name -eq 'cmd.exe' -and $_.CommandLine -like '*run-station.bat*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; $p | Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*station.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; $p | Where-Object { $_.Name -eq 'msedge.exe' -and $_.CommandLine -like '*commando-gold-edge*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
echo Station stopped.
