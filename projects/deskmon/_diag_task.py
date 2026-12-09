# -*- coding: utf-8 -*-
"""诊断：笔记本上「用计划任务把东西显示到交互桌面」这条路现在还通不通。

上一轮明明成功过，现在任务建了、/run 了，日志却一直是空的。逐个环节验：
  1) 计划任务到底有没有被创建、上次运行结果码是多少
  2) 最简单的一条命令（写个文件）能不能跑
  3) 是不是 PowerShell 那层的问题
"""
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'

SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


def ssh(cmd, timeout=180):
    return run(['ssh'] + SSH_OPTS + [HOST, cmd], timeout)


def scp(local, remote):
    return run(['scp'] + SSH_OPTS + [local, '%s:%s' % (HOST, remote)])


TASK = 'DeskMonDiag'

# 极简：写一行字 + 报出会话号
BAT = r'''@echo off
echo PROBE-RAN > C:\Users\SKDD\_diag_out.txt
echo SESSION=%SESSIONNAME% >> C:\Users\SKDD\_diag_out.txt
whoami >> C:\Users\SKDD\_diag_out.txt
'''

local_bat = os.path.join(HERE, '_diag_probe.bat')
with open(local_bat, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(BAT)

print('--- 0) 推 probe.bat ---')
print('scp rc =', scp(local_bat, '/C:/Users/SKDD/_diag_probe.bat')[2])

print('\n--- 1) 清理旧任务/旧输出 ---')
ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
ssh('cmd /c del "C:\\Users\\SKDD\\_diag_out.txt"')

print('\n--- 2) 建任务（先不 /IT，看默认行为）---')
o, e, rc = ssh('cmd /c schtasks /create /tn %s /tr "C:\\Users\\SKDD\\_diag_probe.bat" '
               '/sc once /st 00:00 /f' % TASK)
print('rc =', rc, o[:300], e[:200])

print('\n--- 3) /run ---')
o, e, rc = ssh('cmd /c schtasks /run /tn %s' % TASK)
print('rc =', rc, o[:200], e[:200])

time.sleep(6)
print('\n--- 4) 结果 ---')
o, e, rc = ssh('cmd /c if exist "C:\\Users\\SKDD\\_diag_out.txt" '
               '(type "C:\\Users\\SKDD\\_diag_out.txt") else (echo NO-OUTPUT-FILE)')
print(o or e[:200])

print('\n--- 5) 任务详情（用 PowerShell 的 ScheduledTasks 模块，输出更干净）---')
o, e, rc = ssh('powershell -NoProfile -Command "Get-ScheduledTask -TaskName %s | '
               'Get-ScheduledTaskInfo | Format-List LastRunTime,LastTaskResult,'
               'NumberOfMissedRuns,NextRunTime | Out-String"' % TASK)
print(o[:800] or e[:300])

print('\n--- 6) 当前会话列表 ---')
o, e, rc = ssh('query session')
print(o or e[:200])

print('\n--- 7) 清理 ---')
ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
ssh('cmd /c del "C:\\Users\\SKDD\\_diag_probe.bat" "C:\\Users\\SKDD\\_diag_out.txt"')
print('(ok)')
