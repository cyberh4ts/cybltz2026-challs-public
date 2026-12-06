@echo off
rem Runs the station server and restarts it if it ever exits. Options for station.py come from
rem the command line or from STATION_ARGS (set by start.bat).
cd /d "%~dp0"
:loop
echo [%date% %time%] starting station >> station.log
uv run python station.py %* %STATION_ARGS% >> station.log 2>&1
echo [%date% %time%] station exited with %errorlevel%, restarting >> station.log
ping -n 3 127.0.0.1 > nul
goto loop
