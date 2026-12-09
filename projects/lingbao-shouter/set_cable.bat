@echo off
cd /d "%~dp0"
set "PY=python"
if exist "C:\ProgramData\anaconda3\python.exe" set "PY=C:\ProgramData\anaconda3\python.exe"
"%PY%" set_default_mic.py CABLE
pause
