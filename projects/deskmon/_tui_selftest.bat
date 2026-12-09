@echo off
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
set PY="C:\Program Files\Python312\python.exe"
rem 不要设 COLUMNS/LINES：那会覆盖 shutil.get_terminal_size，测出来是假尺寸
%PY% -c "import py_compile; py_compile.compile(r'C:\Users\SKDD\DeskMon\deskmon_tui.py', doraise=True); print('COMPILE-OK')"
if errorlevel 1 goto FAIL
echo ---ONCE---
%PY% "C:\Users\SKDD\DeskMon\deskmon_tui.py" --once --no-color --no-fit
echo ---RC=%errorlevel%---
goto EOF
:FAIL
echo COMPILE-FAILED
:EOF
