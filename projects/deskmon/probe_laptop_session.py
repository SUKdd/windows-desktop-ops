# -*- coding: utf-8 -*-
"""诊断：笔记本上到底有没有可用的「交互桌面」，SSH 起的进程落在哪个会话。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'

PROBE = r'''@echo off
chcp 936 >nul 2>&1
echo ==QWINSTA==
query session 2>&1
echo ==WHOAMI==
whoami
echo ==SESSION-OF-ME==
query user 2>&1
echo ==RESOLUTION==
wmic path Win32_VideoController get CurrentHorizontalResolution,CurrentVerticalResolution,Name /format:list 2>&1
echo ==EXPLORER==
tasklist /fi "imagename eq explorer.exe" /fo csv 2>&1
echo ==DONE==
'''

path = os.path.join(HERE, '_probe_session.bat')
with open(path, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(PROBE)

SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def run(args, timeout=120):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


o, e, rc = run(['scp'] + SSH_OPTS + [path, '%s:/C:/Users/SKDD/_probe_session.bat' % HOST])
print('scp rc =', rc, e[:200])

o, e, rc = run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c C:\\Users\\SKDD\\_probe_session.bat'])
print(o)
if e:
    print('[stderr]', e[:400])

run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c del "C:\\Users\\SKDD\\_probe_session.bat"'])
