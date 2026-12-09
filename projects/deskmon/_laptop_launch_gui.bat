@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PYW=C:\Program Files\Python312\pythonw.exe"
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PYW%" set "PYW=%PY%"

echo KILL_OLD > C:\Users\SKDD\_deskmon_shot_log.txt
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*deskmon_gui*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
timeout /t 1 /nobreak >nul

echo START_PYW >> C:\Users\SKDD\_deskmon_shot_log.txt
start "DeskMon-WhatToWear" "%PYW%" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab outfit --no-rotate
timeout /t 6 /nobreak >nul

echo PROCS >> C:\Users\SKDD\_deskmon_shot_log.txt
powershell -NoProfile -Command "Get-Process python,pythonw -ErrorAction SilentlyContinue | ForEach-Object { Add-Content -Path C:\Users\SKDD\_deskmon_shot_log.txt -Value ($_.Id.ToString() + '|' + $_.ProcessName + '|' + $_.MainWindowTitle) }"
echo LOG_DONE >> C:\Users\SKDD\_deskmon_shot_log.txt
