# -*- coding: utf-8 -*-
import subprocess
import time
from pathlib import Path

KEY = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon\_keys\id_wb'
HOST = 'SKDD@192.168.5.184'
SSH = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
       '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']
HERE = Path(r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon')


def run(cmd, timeout=90):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    data = r.stdout + r.stderr
    for enc in ('utf-8', 'gbk', 'cp936'):
        try:
            return r.returncode, data.decode(enc)
        except Exception:
            continue
    return r.returncode, data.decode('gbk', 'replace')


def scp(local, remote_rel):
    return run(['scp'] + SSH + [str(HERE / local), '%s:%s' % (HOST, remote_rel)])


print('push bats')
print('verify.bat', scp('_laptop_verify.bat', 'C:/Users/SKDD/DeskMon/_laptop_verify.bat')[0])
print('start.bat', scp('_laptop_start_outfit.bat', 'C:/Users/SKDD/DeskMon/_laptop_start_outfit.bat')[0])

print('\n=== remote verify ===')
rc, out = run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_verify.bat'], timeout=60)
print('rc', rc)
print(out)

print('\n=== remote start outfit GUI ===')
rc, out = run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_start_outfit.bat'], timeout=60)
print('rc', rc)
print(out)

time.sleep(4)
print('\n=== processes ===')
rc, out = run(['ssh'] + SSH + [HOST, r'cmd /c wmic process where "name=python.exe" get processid,commandline'], timeout=40)
print(out)
