# -*- coding: utf-8 -*-
"""强制：杀笔记本旧 GUI → 核对文件 → 重新推送 → 再启动。"""
import os
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = str(HERE / '_keys' / 'id_wb')
HOST = 'SKDD@192.168.5.184'
SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']
REMOTE_DIR = r'C:\Users\SKDD\DeskMon'
PY = r'C:\Program Files\Python312\python.exe'


def run(args, timeout=90):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    out = (r.stdout + r.stderr)
    for enc in ('utf-8', 'gbk', 'cp936'):
        try:
            return r.returncode, out.decode(enc)
        except Exception:
            continue
    return r.returncode, out.decode('gbk', 'replace')


def ssh_cmd(cmd, timeout=60):
    return run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c ' + cmd], timeout=timeout)


print('=== 1) 杀掉笔记本上的 deskmon_gui ===')
code, out = ssh_cmd(r'wmic process where "name=\'python.exe\'" get processid,commandformat,commandline')
# fallback simpler
code, out = ssh_cmd('wmic process where "name=\'python.exe\'" get processid,commandline')
print(out[-1500:])

# kill via python remote one-liner
kill_py = r'''
import subprocess
out = subprocess.check_output("wmic process where \"name='python.exe'\" get ProcessId,CommandLine /format:csv", shell=True, text=True, errors="replace")
killed = []
for line in out.splitlines():
    if "deskmon_gui" in line.lower() or "DeskMon" in line:
        parts = line.strip().split(",")
        if parts:
            pid = parts[-1].strip()
            if pid.isdigit():
                subprocess.call(["taskkill", "/F", "/PID", pid])
                killed.append(pid)
print("KILLED", killed)
'''
# write and push kill script
kill_local = HERE / '_laptop_force_restart.bat'
kill_bat = r'''@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
"%s" -c "import subprocess; out=subprocess.check_output('wmic process where \"name=''python.exe''\" get ProcessId,CommandLine /format:csv', shell=True, text=True, errors='replace'); ks=[]; [ks.append(l.strip().split(',')[-1]) or subprocess.call(['taskkill','/F','/PID',l.strip().split(',')[-1]]) for l in out.splitlines() if 'deskmon' in l.lower() and l.strip().split(',')[-1].strip().isdigit()]; print('KILLED', ks)"
echo ---
"%s" -c "import os; p=r'C:\Users\SKDD\DeskMon\assets'; print('assets', os.listdir(p) if os.path.isdir(p) else 'MISSING')"
"%s" -c "import os,time; files=['deskmon_gui.py','deskmon_tui.py','weather_advice.py'];
import pathlib
d=pathlib.Path(r'C:\Users\SKDD\DeskMon')
for f in files:
 p=d/f; print(f, p.exists(), p.stat().st_size if p.exists() else 0, time.ctime(p.stat().st_mtime) if p.exists() else '')
"
''' % (PY, PY, PY)
kill_local.write_bytes(kill_bat.replace('\n', '\r\n').encode('utf-8'))
print('\n=== 2) 推送重启脚本并执行 ===')
code, out = run(['scp'] + SSH_OPTS + [str(kill_local), '%s:C:/Users/SKDD/_laptop_force_restart.bat' % HOST])
print('scp bat', code, out[-200:])
code, out = ssh_cmd(r'C:\Users\SKDD\_laptop_force_restart.bat', timeout=60)
print(out)

print('\n=== 3) 重新推送全部文件 ===')
files = [
    ('deskmon_gui.py', r'C:\Users\SKDD\DeskMon\deskmon_gui.py'),
    ('deskmon_tui.py', r'C:\Users\SKDD\DeskMon\deskmon_tui.py'),
    ('weather_advice.py', r'C:\Users\SKDD\DeskMon\weather_advice.py'),
]
for local, remote in files:
    src = HERE / local
    code, out = run(['scp'] + SSH_OPTS + [str(src), '%s:%s' % (HOST, remote.replace('\\', '/'))])
    print('scp', local, code, out.strip()[-120:])

# assets
ssh_cmd('cmd /c if not exist C:\\Users\\SKDD\\DeskMon\\assets mkdir C:\\Users\\SKDD\\DeskMon\\assets')
assets = HERE / 'assets'
if assets.is_dir():
    for name in sorted(os.listdir(assets)):
        if not name.lower().endswith('.png'):
            continue
        code, out = run(['scp'] + SSH_OPTS + [str(assets / name),
                        '%s:C:/Users/SKDD/DeskMon/assets/%s' % (HOST, name)])
        print('scp asset', name, code, out.strip()[-100:])

print('\n=== 4) 远程核对：文件大小 + import + asset_path ===')
verify = r'''@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
"%s" -c "import os,pathlib,time; d=pathlib.Path(r'C:\Users\SKDD\DeskMon');
print('GUI', (d/'deskmon_gui.py').stat().st_size, time.ctime((d/'deskmon_gui.py').stat().st_mtime));
print('ASSETS', os.listdir(d/'assets') if (d/'assets').is_dir() else 'MISSING');
import sys; sys.path.insert(0,str(d)); import deskmon_gui as g; print('IMPORT_OK', g.ASSET_DIR); print('PATH', g.outfit_asset_path('tshirt'))"
''' % PY
vlocal = HERE / '_laptop_verify.bat'
vlocal.write_bytes(verify.replace('\n', '\r\n').encode('utf-8'))
run(['scp'] + SSH_OPTS + [str(vlocal), '%s:C:/Users/SKDD/_laptop_verify.bat' % HOST])
code, out = ssh_cmd(r'C:\Users\SKDD\_laptop_verify.bat', timeout=60)
print(out)

print('\n=== 5) 笔记本重新启动 GUI（今日穿搭页）===')
launch = r'''@echo off
chcp 936 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
start "DeskMon-WhatToWear" "C:\Program Files\Python312\python.exe" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab outfit --no-rotate
echo LAUNCHED
'''
llocal = HERE / '_laptop_relaunch.bat'
llocal.write_bytes(launch.replace('\n', '\r\n').encode('gbk'))
run(['scp'] + SSH_OPTS + [str(llocal), '%s:C:/Users/SKDD/_laptop_relaunch.bat' % HOST])
code, out = ssh_cmd(r'C:\Users\SKDD\_laptop_relaunch.bat', timeout=30)
print('launch', code, out[-300:])

time.sleep(3)
code, out = ssh_cmd('wmic process where "name=\'python.exe\'" get processid,commandline')
print('\n=== 6) 启动后进程 ===')
print(out[-2000:])
