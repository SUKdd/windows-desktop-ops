# -*- coding: utf-8 -*-
import subprocess
import time
from pathlib import Path

HERE = Path(r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon')
KEY = str(HERE / '_keys' / 'id_wb')
HOST = 'SKDD@192.168.5.184'
SSH = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12',
       '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def run(cmd, timeout=90):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    data = r.stdout + r.stderr
    for enc in ('utf-8', 'gbk', 'cp936'):
        try:
            return r.returncode, data.decode(enc)
        except Exception:
            continue
    return r.returncode, data.decode('gbk', 'replace')


print('=== task query ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c schtasks /Query /TN DeskMonLaunchGUI /V /FO LIST'])[1][-1500:])

print('=== delete old log, run bat via ssh ===')
run(['ssh'] + SSH + [HOST, r'cmd /c if exist C:\Users\SKDD\_deskmon_shot_log.txt del C:\Users\SKDD\_deskmon_shot_log.txt'])
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_launch_gui.bat'], timeout=40)[1])
time.sleep(4)
print('=== log after ssh bat ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c if exist C:\Users\SKDD\_deskmon_shot_log.txt type C:\Users\SKDD\_deskmon_shot_log.txt else echo NO_LOG'])[1])

print('=== processes via powershell bat ===')
# write simple process bat
proc_bat = r'''@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.ProcessId.ToString() + ' ' + $_.CommandLine }"
echo ---
powershell -NoProfile -Command "Get-Process python -ErrorAction SilentlyContinue | ForEach-Object { $_.Id.ToString() + '|' + $_.MainWindowTitle }"
echo PROC_DONE
'''
p = HERE / '_laptop_procs.bat'
p.write_bytes(proc_bat.replace('\n', '\r\n').encode('utf-8'))
run(['scp'] + SSH + [str(p), '%s:C:/Users/SKDD/DeskMon/_laptop_procs.bat' % HOST])
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_procs.bat'], timeout=40)[1])

print('=== try schtasks again and query Last Result ===')
run(['ssh'] + SSH + [HOST, r'cmd /c schtasks /Delete /TN DeskMonLaunchGUI /F'])
create = r'cmd /c schtasks /Create /TN DeskMonLaunchGUI /TR "C:\Users\SKDD\DeskMon\_laptop_launch_gui.bat" /SC ONCE /ST 23:59 /IT /F'
print(run(['ssh'] + SSH + [HOST, create])[1][-200:])
print(run(['ssh'] + SSH + [HOST, r'cmd /c schtasks /Run /TN DeskMonLaunchGUI'])[1][-200:])
time.sleep(5)
print(run(['ssh'] + SSH + [HOST, r'cmd /c schtasks /Query /TN DeskMonLaunchGUI /V /FO LIST'])[1][-1200:])
print('log2', run(['ssh'] + SSH + [HOST, r'cmd /c if exist C:\Users\SKDD\_deskmon_shot_log.txt type C:\Users\SKDD\_deskmon_shot_log.txt else echo NO_LOG2'])[1])
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_procs.bat'], timeout=40)[1][-800:])
