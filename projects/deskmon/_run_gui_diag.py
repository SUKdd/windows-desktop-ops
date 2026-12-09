# -*- coding: utf-8 -*-
import subprocess
import time
from pathlib import Path

HERE = Path(r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon')
KEY = str(HERE / '_keys' / 'id_wb')
HOST = 'SKDD@192.168.5.184'
SSH = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12',
       '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def run(cmd, timeout=120):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    data = r.stdout + r.stderr
    for enc in ('utf-8', 'gbk', 'cp936'):
        try:
            return r.returncode, data.decode(enc)
        except Exception:
            continue
    return r.returncode, data.decode('gbk', 'replace')


print(run(['scp'] + SSH + [str(HERE / '_laptop_gui_diag.bat'),
                           '%s:C:/Users/SKDD/DeskMon/_laptop_gui_diag.bat' % HOST])[0])
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_gui_diag.bat'], timeout=120)[1])
print('=== OUT FILE ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c type C:\Users\SKDD\_deskmon_gui_out.txt'], timeout=40)[1])
run(['scp'] + SSH + ['%s:C:/Users/SKDD/_deskmon_gui_out.txt' % HOST, str(HERE / '_laptop_gui_out.txt')])
if (HERE / '_laptop_gui_out.txt').exists():
    print('=== LOCAL COPY ===')
    print((HERE / '_laptop_gui_out.txt').read_text(encoding='utf-8', errors='replace'))
