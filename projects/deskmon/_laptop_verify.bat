@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "C:\Users\SKDD\DeskMon\_laptop_verify_files.py"
