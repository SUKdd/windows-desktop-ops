@echo off
title lingbao-shouter
cd /d "%~dp0"
set "PY=python"
if exist "C:\ProgramData\anaconda3\python.exe" set "PY=C:\ProgramData\anaconda3\python.exe"
"%PY%" -u "%~dp0lingbao_shouter.py"
echo.
pause
