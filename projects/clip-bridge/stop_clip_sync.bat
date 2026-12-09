@echo off
cd /d "%~dp0"
"C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy\binaries\python\versions\3.13.12\python.exe" "%~dp0clipsync.py" stop
timeout /t 2 >nul
