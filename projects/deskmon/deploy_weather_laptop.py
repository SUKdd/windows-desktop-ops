# -*- coding: utf-8 -*-
"""把图形界面（含天气页）推到笔记本，并生成天气测试一键入口。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
REMOTE_DIR = 'C:/Users/SKDD/DeskMon'
REMOTE_PY = r'C:\Program Files\Python312\python.exe'

SSH_OPTS = [
    '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=12',
    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
]
SCP_OPTS = SSH_OPTS[:]


def run(cmd, timeout=90):
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).decode('gbk', 'replace')


def ssh(cmd, timeout=90):
    return run(['ssh'] + SSH_OPTS + [HOST, cmd], timeout)


def scp(local, remote):
    return run(['scp'] + SCP_OPTS + [local, '%s:%s' % (HOST, remote)], 120)


# 天气测试 bat：GBK+CRLF，双击直接开天气页
WEATHER_BAT = r'''@echo off
chcp 936 >nul
title 天气与空气质量 - 测试
color 0B
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PY=C:\Program Files\Python312\python.exe"
set "GUI=C:\Users\SKDD\DeskMon\deskmon_gui.py"

echo.
echo   ============================================
echo     天气与空气质量 · 测试入口
echo   ============================================
echo.
echo   [1/2] 检查台式机数据链路...
curl -sf -m 5 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 goto NOLINK
curl -sf -m 5 -o NUL http://127.0.0.1:8777/weather
if errorlevel 1 goto NOWEATHER
echo         链路与天气接口正常
echo.
echo   [2/2] 打开天气界面（固定在天气页，不自动翻页）...
echo         关闭窗口即可退出。
echo.
start "" "%PY%" "%GUI%" --tab weather --no-rotate
timeout /t 2 >nul
exit /b 0

:NOLINK
echo         [x] 连不上台式机看板服务（127.0.0.1:8777）
echo.
echo         请确认：台式机已开机，且 DeskMon 服务 / 隧道在跑。
pause
exit /b 1

:NOWEATHER
echo         [x] 看板服务在，但 /weather 暂时无数据
echo.
echo         可稍后重试，或先双击「台式机监控-一键启动.bat」看传感器。
pause
exit /b 1
'''

# 纯网页版（备用）：直接开浏览器看 JSON + 主看板
WEB_BAT = r'''@echo off
chcp 936 >nul
title 天气网页版
echo 正在打开天气数据（JSON）与主看板...
start "" http://127.0.0.1:8777/weather
timeout /t 1 >nul
start "" http://127.0.0.1:8777/
timeout /t 1 >nul
'''

for name, text in (
    ('天气测试-笔记本.bat', WEATHER_BAT),
    ('查看天气数据.bat', WEB_BAT),
):
    path = os.path.join(HERE, name)
    with open(path, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(text)
    print('本地:', path)

print('\n=== 推送 GUI 依赖文件 ===')
for fname in ('deskmon_gui.py', 'deskmon_tui.py'):
    rc, out = scp(os.path.join(HERE, fname), '%s/%s' % (REMOTE_DIR, fname))
    print(fname, 'rc=', rc, out.strip()[:160])

print('\n=== 推送桌面入口 ===')
for local_name, remote_name in (
    ('天气测试-笔记本.bat', 'C:/Users/SKDD/Desktop/天气测试-DeskMon.bat'),
    ('查看天气数据.bat', 'C:/Users/SKDD/Desktop/查看天气数据.bat'),
):
    rc, out = scp(os.path.join(HERE, local_name), remote_name)
    print(local_name, '->', remote_name, 'rc=', rc, out.strip()[:160])

print('\n=== 远程编译检查 ===')
rc, out = ssh(
    'cmd /c ""C:\\Program Files\\Python312\\python.exe" -c '
    '"import py_compile; py_compile.compile(r\'C:\\Users\\SKDD\\DeskMon\\deskmon_gui.py\', doraise=True); print(\'COMPILE_OK\')"'
)
print(out.strip())

print('\n=== 桌面确认 ===')
rc, out = ssh('cmd /c "dir /b C:\\Users\\SKDD\\Desktop\\*天气*.bat C:\\Users\\SKDD\\Desktop\\*DeskMon*.bat 2>nul"')
print(out.strip())
