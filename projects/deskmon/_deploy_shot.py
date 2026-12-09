# -*- coding: utf-8 -*-
import subprocess
import time
from pathlib import Path

HERE = Path(r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon')
KEY = str(HERE / '_keys' / 'id_wb')
HOST = 'SKDD@192.168.5.184'
SSH = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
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


def scp(local, remote):
    print('scp', local, run(['scp'] + SSH + [str(HERE / local), '%s:%s' % (HOST, remote)])[0])


for local, remote in [
    ('deskmon_gui.py', 'C:/Users/SKDD/DeskMon/deskmon_gui.py'),
    ('_laptop_launch_gui.bat', 'C:/Users/SKDD/DeskMon/_laptop_launch_gui.bat'),
    ('_laptop_launch_task.bat', 'C:/Users/SKDD/DeskMon/_laptop_launch_task.bat'),
    ('_laptop_shot_only.py', 'C:/Users/SKDD/DeskMon/_laptop_shot_only.py'),
    ('_laptop_shot_only.bat', 'C:/Users/SKDD/DeskMon/_laptop_shot_only.bat'),
    ('_laptop_shot_task.bat', 'C:/Users/SKDD/DeskMon/_laptop_shot_task.bat'),
    ('_laptop_poll.bat', 'C:/Users/SKDD/DeskMon/_laptop_poll.bat'),
]:
    scp(local, remote)

print('=== interactive launch task ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_launch_task.bat'], timeout=60)[1][-400:])
time.sleep(8)
print('=== poll ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_poll.bat'], timeout=40)[1][-900:])
print('=== launch log ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c type C:\Users\SKDD\_deskmon_shot_log.txt'], timeout=40)[1])

print('=== interactive shot task ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c C:\Users\SKDD\DeskMon\_laptop_shot_task.bat'], timeout=60)[1][-400:])
time.sleep(12)
print('=== shot log ===')
print(run(['ssh'] + SSH + [HOST, r'cmd /c type C:\Users\SKDD\_deskmon_shot_log.txt'], timeout=40)[1])

LOCAL = HERE / '_laptop_outfit_shot.png'
if LOCAL.exists():
    LOCAL.unlink()
print(run(['scp'] + SSH + ['%s:C:/Users/SKDD/_deskmon_outfit_shot.png' % HOST, str(LOCAL)], timeout=40)[0])
if LOCAL.exists():
    from PIL import Image
    im = Image.open(LOCAL)
    print('PULLED', im.size, LOCAL.stat().st_size)
    dest = HERE / 'outputs' / 'laptop_outfit_shot.png'
    im.save(dest)
    print('saved', dest)
else:
    print('MISSING')
