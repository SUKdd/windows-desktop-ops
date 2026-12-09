@echo off
setlocal
set "PYW=C:/Users/SKDD.I5-14600KF-SKDD/.workbuddy/binaries/python/envs/guiwx/Scripts/pythonw.exe"
if not exist "%PYW%" (
  echo Python runtime not found:
  echo   %PYW%
  echo Recreate it from Anaconda:
  echo   "C://ProgramData//anaconda3//python.exe" -m venv "C://Users//SKDD.I5-14600KF-SKDD//.workbuddy//binaries//python//envs//guiwx"
  pause
  exit /b 1
)
start "" "%PYW%" "%~dp0busy_watch.py"
exit /b 0
