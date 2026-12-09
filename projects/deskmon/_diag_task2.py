# -*- coding: utf-8 -*-
"""验证 /IT（只在用户登录时运行）的任务重启后还灵不灵，并把读文件的方式换成 scp。"""
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'

SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']
TASK = 'DeskMonDiag2'


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


def ssh(cmd, timeout=180):
    return run(['ssh'] + SSH_OPTS + [HOST, cmd], timeout)


def scp_pull(remote, local):
    if os.path.exists(local):
        os.remove(local)
    return run(['scp'] + SSH_OPTS + ['%s:%s' % (HOST, remote),
                                     local.replace('\\', '/')])


def scp_push(local, remote):
    return run(['scp'] + SSH_OPTS + [local, '%s:%s' % (HOST, remote)])


BAT = r'''@echo off
> C:\Users\SKDD\_diag2_out.txt echo PROBE-RAN
>> C:\Users\SKDD\_diag2_out.txt echo SESSIONNAME=%SESSIONNAME%
>> C:\Users\SKDD\_diag2_out.txt whoami
'''

local_bat = os.path.join(HERE, '_diag2.bat')
with open(local_bat, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(BAT)

print('scp push rc =', scp_push(local_bat, '/C:/Users/SKDD/_diag2.bat')[2])

for it_flag, tag in ((['/it'], '/IT'), ([], '无 /IT')):
    print('\n================ %s ================' % tag)
    ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    ssh('cmd /c del "C:\\Users\\SKDD\\_diag2_out.txt"')

    o, e, rc = ssh('cmd /c schtasks /create /tn %s /tr "C:\\Users\\SKDD\\_diag2.bat" '
                   '/sc once /st 00:00 /f %s' % (TASK, ' '.join(it_flag)))
    print('create rc=%s %s' % (rc, (o or e)[:200]))

    o, e, rc = ssh('cmd /c schtasks /run /tn %s' % TASK)
    print('run    rc=%s %s' % (rc, (o or e)[:200]))
    time.sleep(6)

    # 关键：用 scp 拉回来读，别让 PowerShell 去解析 type/paren
    local_out = os.path.join(HERE, '_diag2_out.txt')
    o, e, rc = scp_pull('/C:/Users/SKDD/_diag2_out.txt', local_out)
    if os.path.exists(local_out):
        print('--- 输出文件 ---')
        print(open(local_out, encoding='gbk', errors='replace').read().strip())
    else:
        print('--- 输出文件不存在（说明 bat 根本没跑）---', e[:200])

    o, e, rc = ssh('powershell -NoProfile -Command "Get-ScheduledTask -TaskName %s | '
                   'Get-ScheduledTaskInfo | Format-List LastRunTime,LastTaskResult | Out-String"'
                   % TASK)
    print('任务信息:', ' '.join(o.split()) or e[:200])

    ssh('cmd /c schtasks /delete /tn %s /f' % TASK)

ssh('cmd /c del "C:\\Users\\SKDD\\_diag2.bat" "C:\\Users\\SKDD\\_diag2_out.txt"')
print('\n(清理完成)')
