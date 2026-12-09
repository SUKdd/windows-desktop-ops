@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"
echo === SELFTEST === > C:\Users\SKDD\_deskmon_gui_out.txt
"%PY%" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --self-test --no-rotate >> C:\Users\SKDD\_deskmon_gui_out.txt 2>&1
echo. >> C:\Users\SKDD\_deskmon_gui_out.txt
echo === IMPORT === >> C:\Users\SKDD\_deskmon_gui_out.txt
"%PY%" -c "import sys; sys.path.insert(0, r'C:\Users\SKDD\DeskMon'); import deskmon_gui; print('ok', deskmon_gui.ASSET_DIR)" >> C:\Users\SKDD\_deskmon_gui_out.txt 2>&1
echo. >> C:\Users\SKDD\_deskmon_gui_out.txt
echo === START 5s === >> C:\Users\SKDD\_deskmon_gui_out.txt
start "DeskMon-WhatToWear" "%PY%" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab outfit --no-rotate
timeout /t 5 /nobreak >nul
"%PY%" -c "import subprocess; print(subprocess.check_output(['powershell','-NoProfile','-Command',\"Get-Process python -ErrorAction SilentlyContinue | ForEach-Object { $_.Id.ToString()+'|'+$_.MainWindowTitle }\"], text=True, errors='replace'))" >> C:\Users\SKDD\_deskmon_gui_out.txt 2>&1
echo START_DONE >> C:\Users\SKDD\_deskmon_gui_out.txt
