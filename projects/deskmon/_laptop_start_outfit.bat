@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "C:\Users\SKDD\DeskMon\_laptop_start_outfit.py"
