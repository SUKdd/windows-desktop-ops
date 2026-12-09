# -*- coding: utf-8 -*-
"""向笔记本推送探测 bat，并刷新桌面一键启动入口。"""
import os, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
SSH = [
    'ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
]
SCP = [
    'scp', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
]

PROBE = r'''@echo off
chcp 936 >nul
echo HOST=
hostname
echo ---HEALTH---
curl -sf -m 4 http://127.0.0.1:8777/health
echo.
echo ---DATA_HEAD---
curl -sf -m 4 http://127.0.0.1:8777/data
echo.
echo ---DESKTOP_BATS---
dir /b C:\Users\SKDD\Desktop\*.bat
echo ---TUI---
if exist C:\Users\SKDD\DeskMon\deskmon_tui.py (echo HAS_TUI) else (echo NO_TUI)
echo ---PY---
where python
if exist "C:\Program Files\Python312\python.exe" (echo HAS_PY312) else (echo NO_PY312)
echo ---LISTEN---
netstat -ano | findstr /C:"127.0.0.1:8777" | findstr LISTENING
'''

# 一键启动：优先终端看板，失败则打开网页
# 同时检查链路；链路断了给出清晰提示
ONECLICK = r'''@echo off
chcp 936 >nul
title 台式机监控 - 一键启动
color 0A
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo.
echo   ============================================
echo     台式机监控 · 一键启动
echo   ============================================
echo.
echo   [1/3] 检查到台式机的数据链路...
curl -sf -m 5 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 goto NOLINK
echo         链路正常
echo.
echo   [2/3] 启动终端实时看板（推荐，全屏绿字）
echo         （若本机没有 Python，会自动改开网页版）
echo.
timeout /t 1 >nul
if exist "C:\Users\SKDD\DeskMon\deskmon_tui.py" (
  "%PY%" "C:\Users\SKDD\DeskMon\deskmon_tui.py"
  if errorlevel 9009 goto WEB
  echo.
  echo   [*] 终端看板已退出。
  pause
  exit /b 0
)

:WEB
echo   [3/3] 打开网页版看板...
start "" http://127.0.0.1:8777/
echo.
echo   已用浏览器打开。若页面空白，请等 2 秒刷新。
pause
exit /b 0

:NOLINK
echo         [x] 连不上台式机看板服务（本机 127.0.0.1:8777）
echo.
echo   排查顺序：
echo     1. 台式机是否开机
echo     2. 台式机 DeskMon 服务 / SSH 隧道是否在跑
echo     3. 两台机器是否在同一局域网
echo.
echo   也可以再点一次桌面的「查看台式机传感器.bat」试试网页版。
echo.
pause
exit /b 1
'''

WEB_ONLY = r'''@echo off
chcp 936 >nul
title 查看台式机传感器
echo 正在打开台式机传感器网页看板 ...
start "" http://127.0.0.1:8777/
timeout /t 2 >nul
'''

for name, text in (
    ('_laptop_probe.bat', PROBE),
    ('台式机监控-一键启动.bat', ONECLICK),
    ('查看台式机传感器.bat', WEB_ONLY),
):
    path = os.path.join(HERE, name)
    with open(path, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(text)
    print('本地写入:', path)


def run(cmd, timeout=60):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    out = (r.stdout + r.stderr).decode('gbk', 'replace')
    return r.returncode, out


def ssh(cmd, timeout=60):
    return run(SSH + [HOST, cmd], timeout)


def scp(local, remote):
    return run(SCP + [local, '%s:%s' % (HOST, remote)], 90)


print('\n=== 推送探测 bat ===')
rc, out = scp(os.path.join(HERE, '_laptop_probe.bat'), 'C:/Users/SKDD/_laptop_probe.bat')
print('scp rc=', rc, out.strip()[:300])

print('\n=== 执行探测 ===')
rc, out = ssh('cmd /c "C:\\Users\\SKDD\\_laptop_probe.bat"', timeout=90)
print(out)

print('\n=== 推送桌面入口 ===')
for local_name, remote_name in (
    ('台式机监控-一键启动.bat', 'C:/Users/SKDD/Desktop/台式机监控-一键启动.bat'),
    ('查看台式机传感器.bat', 'C:/Users/SKDD/Desktop/查看台式机传感器.bat'),
):
    rc, out = scp(os.path.join(HERE, local_name), remote_name)
    print(local_name, '->', remote_name, 'rc=', rc, out.strip()[:200])

print('\n=== 确认桌面文件 ===')
rc, out = ssh('cmd /c "dir /b C:\\Users\\SKDD\\Desktop\\*.bat"', timeout=30)
print(out)
