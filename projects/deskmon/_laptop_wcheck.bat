@echo off
chcp 936 >nul
echo ---TK---
"C:\Program Files\Python312\python.exe" -c "import tkinter; print('TK', tkinter.TkVersion)"
echo ---PY---
"C:\Program Files\Python312\python.exe" -c "import sys; print(sys.version)"
echo ---DESKMON_DIR---
dir /b C:\Users\SKDD\DeskMon
echo ---WEATHER_VIA_TUNNEL---
curl -sf -m 5 http://127.0.0.1:8777/weather
echo.
echo ---WEB_HOME_HAS_WEATHER---
curl -sf -m 5 http://127.0.0.1:8777/ | findstr /I "weather Weather ??"
