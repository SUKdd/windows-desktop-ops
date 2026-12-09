# -*- coding: utf-8 -*-
"""探测笔记本环境：写一个 .bat 推过去跑，避开 PowerShell 的引号/变量展开问题。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
REMOTE = 'C:/Users/SKDD/_deskmon_probe.bat'

BAT = r'''@echo off
chcp 936 >nul 2>&1
echo ==OS==
ver
echo ==PY==
where python 2>nul
if errorlevel 1 (echo NO-PYTHON) else (python --version 2>&1)
echo ==PY3==
where python3 2>nul
if errorlevel 1 (echo NO-PYTHON3)
echo ==PYLAUNCHER==
where py 2>nul
if errorlevel 1 (echo NO-PY-LAUNCHER)
echo ==SSH==
where ssh 2>nul
if errorlevel 1 (echo NO-SSH)
echo ==CURL==
where curl 2>nul
if errorlevel 1 (echo NO-CURL)
echo ==SSHKEY==
if exist "%USERPROFILE%\.ssh\id_ed25519" (echo HAVE-ED25519) else (echo NO-ED25519)
if exist "%USERPROFILE%\.ssh\id_rsa" (echo HAVE-RSA) else (echo NO-RSA)
echo ==SSHDIR==
dir /b "%USERPROFILE%\.ssh" 2>nul
echo ==PWSH==
powershell -NoProfile -Command "$PSVersionTable.PSVersion.ToString()"
echo ==CONHOST-VT==
powershell -NoProfile -Command "(Get-ItemProperty 'HKCU:\Console').VirtualTerminalLevel"
echo ==DONE==
'''

with open(os.path.join(HERE, '_probe.bat'), 'w', encoding='gbk', newline='\r\n') as f:
    f.write(BAT)


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


print('--- 推送 ---')
o, e, rc = run(['scp', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=no',
                '-o', 'UserKnownHostsFile=NUL', os.path.join(HERE, '_probe.bat'),
                '%s:%s' % (HOST, REMOTE)])
print('scp rc =', rc, o, e[:200])

print('\n--- 执行 ---')
o, e, rc = run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                HOST, 'cmd /c "%s"' % REMOTE.replace('/', '\\')])
print(o)
if e:
    print('[stderr]', e[:400])

print('\n--- 清理 ---')
o, e, rc = run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=no',
                '-o', 'UserKnownHostsFile=NUL', HOST,
                'cmd /c del "%s"' % REMOTE.replace('/', '\\')])
print('del rc =', rc, o)
