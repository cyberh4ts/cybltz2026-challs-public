@echo off
rem Starts the station server in the background (unless it's already running) and opens the
rem screen in Edge kiosk mode. Extra arguments go to station.py, e.g.  start.bat --camera 1
rem (but not --host or --port: the screen always opens http://127.0.0.1:8090/).
rem Stop everything with stop.bat.
cd /d "%~dp0"
rem Handed to run-station.bat through the environment, so quotes and spaces survive.
set "STATION_ARGS=%*"

powershell -NoProfile -Command "if (Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'cmd.exe' -and $_.CommandLine -like '*run-station.bat*' }) { exit 0 } else { exit 1 }"
if errorlevel 1 (
    powershell -NoProfile -Command "Start-Process cmd -ArgumentList '/c run-station.bat' -WorkingDirectory '%~dp0' -WindowStyle Hidden"
)

echo Waiting for the station to come up...
rem Checked with netstat rather than PowerShell, which managed laptops often restrict. A
rem listening socket shows 0.0.0.0:0 as its remote end (the state name is translated).
rem Give up after about three minutes (the first run downloads the pose model).
set /a tries=0
:wait
netstat -an -p tcp | findstr /r /c:"127\.0\.0\.1:8090  *0\.0\.0\.0:0 " > nul
if not errorlevel 1 goto ready
set /a tries+=1
if %tries% geq 180 goto failed
ping -n 2 127.0.0.1 > nul
goto wait
:ready

start "" msedge --kiosk http://127.0.0.1:8090/ --edge-kiosk-type=fullscreen --no-first-run --autoplay-policy=no-user-gesture-required --user-data-dir="%TEMP%\commando-gold-edge"
exit /b 0

:failed
echo The station did not start. See "%~dp0station.log" for the reason.
echo It keeps retrying in the background; run stop.bat to stop it.
pause
exit /b 1
