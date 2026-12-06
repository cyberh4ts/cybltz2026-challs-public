@echo off
rem One-time setup for the station laptop. Needs internet once; afterwards the station runs offline.
rem Installs Python 3.12 and the packages (about 300 MB) and checks the pose model.
cd /d "%~dp0"

where uv > nul 2> nul
if errorlevel 1 if not exist uv.exe (
    echo uv is not installed. Install it with:
    echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    echo then open a new window and run setup.bat again.
    pause
    exit /b 1
)

echo Installing Python and packages...
uv sync
if errorlevel 1 goto failed

echo Checking the pose model...
uv run python -c "from pose import PoseTracker; PoseTracker().close()"
if errorlevel 1 goto failed

echo.
echo Setup finished. Double-click start.bat to open the station.
pause
exit /b 0

:failed
echo.
echo Setup failed; see the messages above. Check the internet connection and run setup.bat again.
pause
exit /b 1
