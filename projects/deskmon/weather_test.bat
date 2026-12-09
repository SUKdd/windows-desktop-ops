@echo off
chcp 936 >nul
title DeskMon Weather Test
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PY=C:\Program Files\Python312\python.exe"
set "GUI=C:\Users\SKDD\DeskMon\deskmon_gui.py"
curl -sf -m 5 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 exit /b 1
start "" "%PY%" "%GUI%" --tab weather --no-rotate