@echo off
setlocal
set "PY=C:/Users/SKDD.I5-14600KF-SKDD/.workbuddy/binaries/python/envs/guiwx/Scripts/python.exe"
set "BUSY_WATCH_KEEP_CONSOLE=1"
if not exist "%PY%" (
  echo Python runtime not found: %PY%
  pause
  exit /b 1
)
"%PY%" "%~dp0busy_watch.py"
echo.
echo exit code: %ERRORLEVEL%
pause
