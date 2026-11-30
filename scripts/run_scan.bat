@echo off
cd /d "C:\Users\abhishek\Development\my-job-discovery"

if not exist logs mkdir logs

".venv\Scripts\python.exe" scripts\test_live_matching.py > "logs\latest_scan.log" 2>&1

exit /b %ERRORLEVEL%