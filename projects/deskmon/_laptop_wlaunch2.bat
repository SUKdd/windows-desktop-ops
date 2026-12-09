@echo off
chcp 936 >nul
cd /d C:\Users\SKDD\DeskMon
start "DeskMonWeather" "C:\Program Files\Python312\python.exe" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab weather --no-rotate > C:\Users\SKDD\DeskMon\gui_weather_stdout.log 2> C:\Users\SKDD\DeskMon\gui_weather_stderr.log
echo STARTED
