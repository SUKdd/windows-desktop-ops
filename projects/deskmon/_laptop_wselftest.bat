@echo off
chcp 936 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
"C:\Program Files\Python312\python.exe" -c "import py_compile; py_compile.compile(r'C:\Users\SKDD\DeskMon\deskmon_gui.py', doraise=True); print('COMPILE_OK')"
"C:\Program Files\Python312\python.exe" -c "import sys; sys.path.insert(0, r'C:\Users\SKDD\DeskMon'); import deskmon_gui; print('IMPORT_OK')"
curl -sf -m 5 http://127.0.0.1:8777/weather
echo.
dir /b C:\Users\SKDD\Desktop\*天气*.bat
