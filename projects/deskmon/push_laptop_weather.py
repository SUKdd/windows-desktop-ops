# -*- coding: utf-8 -*-
"""把带天气页的 deskmon_gui.py 推到笔记本，并生成桌面天气一键启动入口。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']
SCP_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']

REMOTE_DIR = r'C:\Users\SKDD\DeskMon'
REMOTE_GUI = r'C:\Users\SKDD\DeskMon\deskmon_gui.py'
REMOTE_BAT = r'C:\Users\SKDD\Desktop\天气测试-DeskMon.bat'
PY = r'C:\Program Files\Python312\python.exe'

# 笔记本上：先测链路，再开天气页（固定不轮播）
BAT = r'''@echo off
chcp 936 >nul
title DeskMon 天气测试（笔记本）
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo.
echo   ============================================
echo     DeskMon 天气测试（笔记本）
echo   ============================================
echo.
echo   [1/2] 检查到台式机的天气数据链路...
curl -sf -m 5 -o NUL http://127.0.0.1:8777/weather
if errorlevel 1 goto NOLINK
echo         链路正常
echo.
echo   [2/2] 打开今日穿搭与温度曲线界面...
timeout /t 1 /nobreak >nul
"%PY%" "C:\Users\SKDD\DeskMon\deskmon_gui.py" --tab outfit --no-rotate
echo.
echo   [*] 天气界面已关闭。
pause
exit /b 0

:NOLINK
echo         [x] 连不上台式机天气接口（本机 127.0.0.1:8777/weather）
echo.
echo   请确认：
echo     1. 台式机已开机且 DeskMon 服务在跑
echo     2. SSH 隧道正常（可先双击「台式机监控-一键启动.bat」）
echo     3. 两台机器在同一局域网
echo.
pause
exit /b 1
'''

bat_local = os.path.join(HERE, '天气测试-DeskMon.bat')
with open(bat_local, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(BAT)
print('本地写入:', bat_local)


def run(cmd, timeout=90):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode('gbk', 'replace')


print('\n=== 推送 deskmon_gui.py ===')
rc, out = run(['scp'] + SCP_OPTS + [os.path.join(HERE, 'deskmon_gui.py'),
                                    '%s:%s' % (HOST, REMOTE_GUI.replace('\\', '/'))])
print('scp gui rc=', rc, out.strip()[-200:])

print('\n=== 推送 deskmon_tui.py（GUI 依赖 fetch/sensor_name）===')
rc, out = run(['scp'] + SCP_OPTS + [os.path.join(HERE, 'deskmon_tui.py'),
                                    '%s:%s' % (HOST, (REMOTE_DIR + r'\deskmon_tui.py').replace('\\', '/'))])
print('scp tui rc=', rc, out.strip()[-200:])

print('\n=== 推送 weather_advice.py（穿衣/曲线回退计算）===')
rc, out = run(['scp'] + SCP_OPTS + [os.path.join(HERE, 'weather_advice.py'),
                                    '%s:%s' % (HOST, (REMOTE_DIR + r'\weather_advice.py').replace('\\', '/'))])
print('scp advice rc=', rc, out.strip()[-200:])

print('\n=== 推送 assets（可爱穿搭插画）===')
remote_assets = (REMOTE_DIR + r'\assets').replace('\\', '/')
rc, out = run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c if not exist C:\\Users\\SKDD\\DeskMon\\assets mkdir C:\\Users\\SKDD\\DeskMon\\assets'])
print('mkdir assets rc=', rc, out.strip()[-120:])
assets_dir = os.path.join(HERE, 'assets')
if os.path.isdir(assets_dir):
    for name in sorted(os.listdir(assets_dir)):
        if not name.lower().endswith('.png'):
            continue
        rc, out = run(['scp'] + SCP_OPTS + [os.path.join(assets_dir, name),
                                            '%s:%s/%s' % (HOST, remote_assets, name)])
        print('scp asset', name, 'rc=', rc, out.strip()[-120:])
else:
    print('no local assets dir')

print('\n=== 推送桌面天气入口 ===')
rc, out = run(['scp'] + SCP_OPTS + [bat_local, '%s:%s' % (HOST, REMOTE_BAT.replace('\\', '/'))])
print('scp bat rc=', rc, out.strip()[-200:])

print('\n=== 远程自检（编译 + 导入 + 拉一次 weather）===')
CHECK = r'''@echo off
chcp 936 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
"C:\Program Files\Python312\python.exe" -c "import py_compile; py_compile.compile(r'C:\Users\SKDD\DeskMon\deskmon_gui.py', doraise=True); print('COMPILE_OK')"
"C:\Program Files\Python312\python.exe" -c "import sys; sys.path.insert(0, r'C:\Users\SKDD\DeskMon'); import deskmon_gui; print('IMPORT_OK')"
curl -sf -m 5 http://127.0.0.1:8777/weather
echo.
dir /b C:\Users\SKDD\Desktop\*天气*.bat
'''
check_local = os.path.join(HERE, '_laptop_wselftest.bat')
with open(check_local, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(CHECK)
rc, out = run(['scp'] + SCP_OPTS + [check_local, '%s:C:/Users/SKDD/_laptop_wselftest.bat' % HOST])
print('scp check rc=', rc)
rc, out = run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c C:\\Users\\SKDD\\_laptop_wselftest.bat'], timeout=90)
print(out)

print('\n=== 在笔记本上启动天气界面 ===')
LAUNCH = r'''@echo off
chcp 936 >nul
start "DeskMon Weather" "C:\Users\SKDD\Desktop\天气测试-DeskMon.bat"
'''
launch_local = os.path.join(HERE, '_laptop_wlaunch.bat')
with open(launch_local, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(LAUNCH)
rc, out = run(['scp'] + SCP_OPTS + [launch_local, '%s:C:/Users/SKDD/_laptop_wlaunch.bat' % HOST])
print('scp launch rc=', rc)
rc, out = run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c C:\\Users\\SKDD\\_laptop_wlaunch.bat'], timeout=20)
print('launch rc=', rc, out.strip()[-200:])
