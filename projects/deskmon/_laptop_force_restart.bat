@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
"C:\Program Files\Python312\python.exe" -c "import subprocess; out=subprocess.check_output('wmic process where \"name=''python.exe''\" get ProcessId,CommandLine /format:csv', shell=True, text=True, errors='replace'); ks=[]; [ks.append(l.strip().split(',')[-1]) or subprocess.call(['taskkill','/F','/PID',l.strip().split(',')[-1]]) for l in out.splitlines() if 'deskmon' in l.lower() and l.strip().split(',')[-1].strip().isdigit()]; print('KILLED', ks)"
echo ---
"C:\Program Files\Python312\python.exe" -c "import os; p=r'C:\Users\SKDD\DeskMon\assets'; print('assets', os.listdir(p) if os.path.isdir(p) else 'MISSING')"
"C:\Program Files\Python312\python.exe" -c "import os,time; files=['deskmon_gui.py','deskmon_tui.py','weather_advice.py'];
import pathlib
d=pathlib.Path(r'C:\Users\SKDD\DeskMon')
for f in files:
 p=d/f; print(f, p.exists(), p.stat().st_size if p.exists() else 0, time.ctime(p.stat().st_mtime) if p.exists() else '')
"
