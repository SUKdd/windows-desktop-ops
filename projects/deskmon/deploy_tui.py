# -*- coding: utf-8 -*-
"""把终端看板推到笔记本，并在桌面生成双击入口。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'

REMOTE_DIR = r'C:\Users\SKDD\DeskMon'
REMOTE_TUI = r'C:\Users\SKDD\DeskMon\deskmon_tui.py'
REMOTE_BAT = r'C:\Users\SKDD\Desktop\台式机监控-终端.bat'
REMOTE_TEST = r'C:\Users\SKDD\_tui_selftest.bat'

BAT = r'''@echo off
chcp 65001 >nul 2>&1
title DESKMON // 台式机传感器终端
color 0A
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set PY="C:\Program Files\Python312\python.exe"

echo.
echo   [*] DESKMON - 正在连接台式机 ...
curl -sf -m 6 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 goto NOLINK

echo   [*] 链路正常，进入监控界面（按 Ctrl+C 退出）
timeout /t 1 >nul
rem 控制台尺寸由 deskmon_tui.py 自己按屏幕算，这里不用 mode con
%PY% "C:\Users\SKDD\DeskMon\deskmon_tui.py"
echo.
echo   [*] DeskMon 已退出。
pause
exit /b 0

:NOLINK
echo.
echo   [x] 连不上台式机的看板服务。
echo.
echo       排查顺序：
echo         1. 台式机是否开着机
echo         2. 台式机上 DeskMon 服务是否在跑
echo         3. 两台机器是否在同一网络
echo.
echo       也可以先双击桌面的「查看台式机传感器.bat」用浏览器看。
echo.
pause
exit /b 1
'''

SELFTEST = r'''@echo off
chcp 65001 >nul 2>&1
set PYTHONIOENCODING=utf-8
set PY="C:\Program Files\Python312\python.exe"
rem 不要设 COLUMNS/LINES：那会覆盖 shutil.get_terminal_size，测出来是假尺寸
%PY% -c "import py_compile; py_compile.compile(r'C:\Users\SKDD\DeskMon\deskmon_tui.py', doraise=True); print('COMPILE-OK')"
if errorlevel 1 goto FAIL
echo ---ONCE---
%PY% "C:\Users\SKDD\DeskMon\deskmon_tui.py" --once --no-color --no-fit
echo ---RC=%errorlevel%---
goto EOF
:FAIL
echo COMPILE-FAILED
:EOF
'''

# 桌面 .bat / 自检 .bat 都必须 GBK + CRLF，否则中文会乱码
for name, text in (('_tui_launcher.bat', BAT), ('_tui_selftest.bat', SELFTEST)):
    with open(os.path.join(HERE, name), 'w', encoding='gbk', newline='\r\n') as f:
        f.write(text)


def run(args, timeout=240):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def ssh(cmd, timeout=240):
    return run(['ssh'] + SSH_OPTS + [HOST, cmd], timeout)


def scp(local, remote):
    return run(['scp'] + SSH_OPTS + [local, '%s:%s' % (HOST, remote)])


print('--- 1) 建目录 ---')
print(ssh('cmd /c if not exist "%s" mkdir "%s"' % (REMOTE_DIR, REMOTE_DIR))[0] or '(ok)')

print('\n--- 2) 推送 deskmon_tui.py ---')
o, e, rc = scp(os.path.join(HERE, 'deskmon_tui.py'), REMOTE_TUI.replace('\\', '/'))
print('scp rc =', rc, e[:200])

print('\n--- 3) 推送桌面启动器 ---')
o, e, rc = scp(os.path.join(HERE, '_tui_launcher.bat'), REMOTE_BAT.replace('\\', '/'))
print('scp rc =', rc, e[:200])

print('\n--- 4) 推送自检脚本并运行 ---')
o, e, rc = scp(os.path.join(HERE, '_tui_selftest.bat'), REMOTE_TEST.replace('\\', '/'))
print('scp rc =', rc, e[:200])
o, e, rc = ssh('cmd /c "%s"' % REMOTE_TEST)
print(o[:2500])
if e:
    print('[stderr]', e[:400])

print('\n--- 5) 清理自检脚本 ---')
print(ssh('cmd /c del "%s"' % REMOTE_TEST)[0] or '(ok)')
