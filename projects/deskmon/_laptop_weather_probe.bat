@echo off
chcp 936 >nul
echo ---PY---
"C:\Program Files\Python312\python.exe" -c "import tkinter; print('tk', tkinter.TkVersion)"
echo ---HEALTH---
curl -sf -m 4 http://127.0.0.1:8777/health
echo.
echo ---WEATHER_HEAD---
curl -sf -m 6 http://127.0.0.1:8777/weather
echo.
echo ---DESKMON_DIR---
dir /b C:\Users\SKDD\DeskMon
