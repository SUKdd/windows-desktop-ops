# -*- coding: utf-8 -*-
import subprocess
import time
from pathlib import Path

KEY = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon\_keys\id_wb'
HOST = 'SKDD@192.168.5.184'
SSH = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12',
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


print('push script')
print(run(['scp'] + SSH + [str(HERE / '_laptop_shot_outfit.py'),
                           '%s:C:/Users/SKDD/DeskMon/_laptop_shot_outfit.py' % HOST])[0])

print('clear log')
run(['ssh'] + SSH + [HOST, r'cmd /c if exist C:\Users\SKDD\_deskmon_shot_log.txt del C:\Users\SKDD\_deskmon_shot_log.txt'])

print('recreate task')
run(['ssh'] + SSH + [HOST, r'cmd /c schtasks /Delete /TN DeskMonOutfitShot /F'])
create_cmd = r'cmd /c schtasks /Create /TN DeskMonOutfitShot /TR "C:\Users\SKDD\DeskMon\_laptop_shot_outfit.bat" /SC ONCE /ST 23:59 /RU SKDD /IT /F'
rc, out = run(['ssh'] + SSH + [HOST, create_cmd])
print('create', rc, out.strip()[-250:])
rc, out = run(['ssh'] + SSH + [HOST, r'cmd /c schtasks /Run /TN DeskMonOutfitShot'])
print('run', rc, out.strip()[-250:])

time.sleep(10)
rc, out = run(['ssh'] + SSH + [HOST, r'cmd /c type C:\Users\SKDD\_deskmon_shot_log.txt'])
print('=== LOG ===')
print(out)

LOCAL = HERE / '_laptop_outfit_shot.png'
if LOCAL.exists():
    LOCAL.unlink()
run(['scp'] + SSH + ['%s:C:/Users/SKDD/_deskmon_outfit_shot.png' % HOST, str(LOCAL)])
run(['scp'] + SSH + ['%s:C:/Users/SKDD/_deskmon_shot_log.txt' % HOST, str(HERE / '_laptop_shot_log.txt')])
if LOCAL.exists():
    from PIL import Image
    im = Image.open(LOCAL)
    print('PULLED', im.size, LOCAL.stat().st_size)
    dest = HERE / 'outputs' / 'laptop_outfit_shot.png'
    im.save(dest)
    rgb = im.convert('RGB')
    print('tl', rgb.getpixel((3, 3)), 'mid', rgb.getpixel((im.width // 2, im.height // 2)),
          'left', rgb.getpixel((min(100, im.width - 1), im.height // 2)))
    print('saved', dest)
else:
    print('MISSING SHOT')
