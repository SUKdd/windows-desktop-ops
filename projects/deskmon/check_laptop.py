# -*- coding: utf-8 -*-
"""检查笔记本上的快捷方式是否就绪，并确认隧道端口是通的。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'


def remote(ps_cmd):
    r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                        '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                        HOST, ps_cmd], capture_output=True, timeout=90)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip())


print('=== 1) 笔记本上的快捷方式 ===')
out, err = remote('type "C:\\Users\\SKDD\\Desktop\\查看台式机传感器.bat"')
print(out or '(空)')
if err:
    print('[stderr]', err[:300])

print('\n=== 2) 笔记本桌面上的文件 ===')
out, err = remote('dir /b "C:\\Users\\SKDD\\Desktop\\*.bat"')
print(out or '(没有 bat 文件)')

print('\n=== 3) 笔记本本地 8777 是否被隧道占用 ===')
ps = ("(Get-NetTCPConnection -State Listen -LocalPort 8777 -ErrorAction SilentlyContinue | "
      "Select-Object LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize | Out-String)")
out, err = remote('powershell -NoProfile -Command "%s"' % ps.replace('"', '\\"'))
print(out or '(没有监听)')
if err:
    print('[stderr]', err[:300])

print('\n=== 4) 笔记本能不能真的打开看板 ===')
ps2 = ("try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8777/health' "
       "-UseBasicParsing -TimeoutSec 8; 'HEALTH=' + $r.StatusCode + ' ' + $r.Content } "
       "catch { 'FAIL: ' + $_.Exception.Message }")
out, err = remote('powershell -NoProfile -Command "%s"' % ps2.replace('"', '\\"'))
print(out or '(空)')
if err:
    print('[stderr]', err[:300])
