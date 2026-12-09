@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
cd /d C:\Users\SKDD\DeskMon
"C:\Program Files\Python312\python.exe" deskmon_gui.py --tab weather --no-rotate --self-test > gui_weather_test.log 2>&1
echo RC=%errorlevel%
type gui_weather_test.log
