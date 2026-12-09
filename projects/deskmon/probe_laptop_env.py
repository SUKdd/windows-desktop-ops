# -*- coding: utf-8 -*-
"""探测笔记本具备哪些运行时，决定终端看板用什么写。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'


def remote(cmd):
    r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                        '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                        HOST, cmd], capture_output=True, timeout=90)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip())


CHECKS = [
    ('系统版本', 'ver'),
    ('Python', 'where python & python --version'),
    ('Python3', 'where python3'),
    ('PowerShell 版本', 'powershell -NoProfile -Command "$PSVersionTable.PSVersion.ToString()"'),
    ('是否存在 .ssh 目录', 'if exist "%USERPROFILE%\\.ssh\\id_ed25519" (echo YES) else (echo NO)'),
    ('ssh 客户端', 'where ssh'),
    ('curl', 'where curl'),
]


for name, cmd in CHECKS:
    out, err = remote(cmd)
    print('=== %s ===' % name)
    print(out or '(空)')
    if err and 'not recognized' not in err.lower():
        print('[stderr]', err[:200])
    print()
