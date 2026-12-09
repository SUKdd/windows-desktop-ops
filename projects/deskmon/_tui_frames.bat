@echo off
chcp 65001 >nul 2>&1
color 0A
set PYTHONIOENCODING=utf-8
"C:\Program Files\Python312\python.exe" "C:\Users\SKDD\DeskMon\deskmon_tui.py" --size 150x48 --frames 3 --interval 0.5
