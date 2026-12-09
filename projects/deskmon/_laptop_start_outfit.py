# -*- coding: utf-8 -*-
"""笔记本：杀掉旧 deskmon_gui，再启动新界面（今日穿搭）。"""
import subprocess
import sys
import time

out = subprocess.check_output(
    ['wmic', 'process', 'where', "name='python.exe'", 'get', 'ProcessId,CommandLine'],
    text=True, errors='replace')
killed = []
for line in out.splitlines():
    low = line.lower()
    if 'deskmon_gui' not in low:
        continue
    parts = line.split()
    if not parts:
        continue
    pid = parts[-1].strip()
    if pid.isdigit():
        subprocess.call(['taskkill', '/F', '/PID', pid])
        killed.append(pid)
print('killed_old_gui', killed)
time.sleep(0.5)

py = r'C:\Program Files\Python312\python.exe'
gui = r'C:\Users\SKDD\DeskMon\deskmon_gui.py'
# 证明资源在
from pathlib import Path
assets = Path(r'C:\Users\SKDD\DeskMon\assets')
print('assets', list(assets.glob('*.png')) if assets.is_dir() else 'MISSING')

cmd = [py, gui, '--tab', 'outfit', '--no-rotate']
print('starting', cmd)
# 不阻塞：交给用户看的桌面窗口
CREATE_NEW_CONSOLE = 0x00000010
subprocess.Popen(cmd, cwd=r'C:\Users\SKDD\DeskMon', creationflags=CREATE_NEW_CONSOLE)
print('LAUNCHED_NEW_GUI')
