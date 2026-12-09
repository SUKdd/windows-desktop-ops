@echo off
chcp 936 >nul
echo HOST=
hostname
echo ---HEALTH---
curl -sf -m 4 http://127.0.0.1:8777/health
echo.
echo ---DATA_HEAD---
curl -sf -m 4 http://127.0.0.1:8777/data
echo.
echo ---DESKTOP_BATS---
dir /b C:\Users\SKDD\Desktop\*.bat
echo ---TUI---
if exist C:\Users\SKDD\DeskMon\deskmon_tui.py (echo HAS_TUI) else (echo NO_TUI)
echo ---PY---
where python
if exist "C:\Program Files\Python312\python.exe" (echo HAS_PY312) else (echo NO_PY312)
echo ---LISTEN---
netstat -ano | findstr /C:"127.0.0.1:8777" | findstr LISTENING
