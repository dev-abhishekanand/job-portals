@echo off
setlocal
cd /d "%~dp0.."

set "PYTHON=%CD%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"

echo Starting My Job Tracker dashboard...
start "My Job Tracker Dashboard" "%PYTHON%" scripts\tracker_dashboard.py

timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:8765"

endlocal
