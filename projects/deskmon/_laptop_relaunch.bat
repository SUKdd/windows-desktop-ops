@echo off
chcp 936 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
start "DeskMon-WhatToWear" "C:\Program Files\Python312\python.exe" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab outfit --no-rotate
echo LAUNCHED
