# -*- coding: utf-8 -*-
"""确认笔记本桌面上的入口文件与 TUI 文件都已就位。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'

LIST = r'''@echo off
chcp 936 >nul 2>&1
echo ==DESKTOP==
dir /b "%USERPROFILE%\Desktop\*.bat" 2>nul
echo ==DESKTOP-ALL==
dir "%USERPROFILE%\Desktop" 2>nul | findstr /i "bat DeskMon deskmon"
echo ==DESKMON-DIR==
dir "%USERPROFILE%\DeskMon" 2>nul
echo ==HEALTH==
curl -sf -m 6 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 (echo HEALTH-FAIL) else (echo HEALTH-OK)
echo ==DONE==
'''

with open(os.path.join(HERE, '_list.bat'), 'w', encoding='gbk', newline='\r\n') as f:
    f.write(LIST)


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']

run(['scp'] + SSH_OPTS + [os.path.join(HERE, '_list.bat'), HOST + ':/C:/Users/SKDD/_list.bat'])
o, e, rc = run(['ssh'] + SSH_OPTS + [HOST, r'cmd /c "C:\Users\SKDD\_list.bat"'])
print(o)
if e:
    print('[stderr]', e[:300])
run(['ssh'] + SSH_OPTS + [HOST, r'cmd /c del "C:\Users\SKDD\_list.bat"'])
