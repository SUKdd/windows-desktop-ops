# -*- coding: utf-8 -*-
"""为什么 .bat 里调 powershell 就没反应？逐步缩。

diag2 证明了：计划任务能跑 .bat（cmd 内建命令有效）。
现在测 .bat 里能不能调到 powershell。
"""
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
TASK = 'DeskMonDiag3'

SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


def ssh(cmd, timeout=180):
    return run(['ssh'] + SSH_OPTS + [HOST, cmd], timeout)


def pull(remote, local):
    if os.path.exists(local):
        os.remove(local)
    return run(['scp'] + SSH_OPTS + ['%s:%s' % (HOST, remote),
                                     local.replace('\\', '/')])


def push(local, remote):
    return run(['scp'] + SSH_OPTS + [local, '%s:%s' % (HOST, remote)])


OUT = os.path.join(HERE, '_diag3_out.txt')

CASES = [
    ('裸 powershell 名', r'''@echo off
> C:\Users\SKDD\_diag3_out.txt echo STEP1
powershell -NoProfile -Command "Add-Content C:\Users\SKDD\_diag3_out.txt 'POWERSHELL-BARE-OK'" 2>> C:\Users\SKDD\_diag3_out.txt
>> C:\Users\SKDD\_diag3_out.txt echo RC=%errorlevel%
'''),
    ('全路径 powershell', r'''@echo off
> C:\Users\SKDD\_diag3_out.txt echo STEP1
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "Add-Content C:\Users\SKDD\_diag3_out.txt 'POWERSHELL-FULL-OK'" 2>> C:\Users\SKDD\_diag3_out.txt
>> C:\Users\SKDD\_diag3_out.txt echo RC=%errorlevel%
'''),
    ('powershell -File 一个脚本', r'''@echo off
> C:\Users\SKDD\_diag3_out.txt echo STEP1
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\SKDD\_diag3.ps1" 2>> C:\Users\SKDD\_diag3_out.txt
>> C:\Users\SKDD\_diag3_out.txt echo RC=%errorlevel%
'''),
]

PS1 = "Add-Content C:\\Users\\SKDD\\_diag3_out.txt 'PS1-FILE-RAN'\n"

with open(os.path.join(HERE, '_diag3.ps1'), 'wb') as f:
    f.write(b'\xef\xbb\xbf' + PS1.replace('\n', '\r\n').encode('utf-8'))
print('push ps1 rc =', push(os.path.join(HERE, '_diag3.ps1'),
                             '/C:/Users/SKDD/_diag3.ps1')[2])

for tag, bat in CASES:
    print('\n=========== %s ===========' % tag)
    local_bat = os.path.join(HERE, '_diag3.bat')
    with open(local_bat, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(bat)
    print('push bat rc =', push(local_bat, '/C:/Users/SKDD/_diag3.bat')[2])

    ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    ssh('cmd /c del "C:\\Users\\SKDD\\_diag3_out.txt"')
    o, e, rc = ssh('cmd /c schtasks /create /tn %s /tr "C:\\Users\\SKDD\\_diag3.bat" '
                   '/sc once /st 00:00 /f /it' % TASK)
    print('create:', (o or e)[:120])
    o, e, rc = ssh('cmd /c schtasks /run /tn %s' % TASK)
    print('run   :', (o or e)[:120])
    time.sleep(6)

    pull('/C:/Users/SKDD/_diag3_out.txt', OUT)
    if os.path.exists(OUT):
        print('--- 输出 ---')
        print(open(OUT, encoding='gbk', errors='replace').read().strip())
    else:
        print('--- 没有输出文件 ---')

ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
ssh('cmd /c del "C:\\Users\\SKDD\\_diag3.bat" "C:\\Users\\SKDD\\_diag3.ps1" '
    '"C:\\Users\\SKDD\\_diag3_out.txt"')
print('\n(清理完成)')
