@echo off
chcp 936 >nul
"C:\Program Files\Python312\python.exe" -c "import py_compile; py_compile.compile(r'C:\Users\SKDD\DeskMon\deskmon_gui.py', doraise=True); print('COMPILE_OK')"
if errorlevel 1 exit /b 1
start "DESKMON-WEATHER" "C:\Program Files\Python312\python.exe" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab weather --no-rotate
timeout /t 3 >nul
echo LAUNCHED
