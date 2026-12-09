# -*- coding: utf-8 -*-
"""生成两个 .bat（GBK+CRLF）：台式机上一个给用户双击开数据输出；笔记本上一个用来看板。"""
import os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.join(os.path.expanduser('~'), 'Desktop')
PS1 = os.path.join(HERE, 'elevate_aida.ps1')
RESULT = os.path.join(HERE, 'elevate_aida.result.txt')
LOG = os.path.join(HERE, 'elevate_aida.log')

desktop_bat = '''@echo off
chcp 936 >nul
title 开启 AIDA64 数据输出（只需做一次）
echo ============================================================
echo   让 AIDA64 把传感器数据写出来，笔记本就能看到台式机的温度
echo.
echo   会做的事：
echo     1. 关闭 AIDA64  -^>  修改配置  -^>  重新打开 AIDA64
echo     2. 自动备份原配置，并生成一键回滚脚本
echo     3. 给 8777 端口加一条「仅本地子网」的入站放行规则
echo.
echo   你只需要：在接下来弹出的 UAC 窗口点「是」
echo ============================================================
echo.
pause
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','{ps1}'"
echo.
echo ================== 执行结果 ==================
type "{result}" 2>nul
echo.
echo 完整日志： {log}
echo.
echo 做完后回到 WorkBuddy 告诉我「好了」即可。
pause
'''.format(ps1=PS1, result=RESULT, log=LOG)

# 放到桌面 + 项目目录各一份
targets = [os.path.join(HERE, '一键开启AIDA64数据输出.bat'),
           os.path.join(DESKTOP, '一键开启AIDA64数据输出.bat')]
for t in targets:
    with open(t, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(desktop_bat)
    print('写入:', t)

# ---- 笔记本侧：一个双击就打开看板的 bat ----
laptop_bat = '''@echo off
chcp 936 >nul
title 台式机传感器看板
echo 正在打开台式机传感器看板 ...
start "" "http://127.0.0.1:8777/"
echo.
echo 如果浏览器显示打不开，说明台式机上的 DeskMon 服务没在跑，
echo 或者两台机器不在同一个网络里。
timeout /t 3 >nul
'''
local = os.path.join(HERE, '笔记本_打开台式机看板.bat')
with open(local, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(laptop_bat)
print('写入:', local)

# 推到笔记本桌面
KEY = os.path.join(HERE, '_keys', 'id_wb')
r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                    'SKDD@192.168.5.184',
                    'New-Item -ItemType Directory -Force -Path "$env:USERPROFILE\\Desktop" | Out-Null; '
                    'echo ok'],
                   capture_output=True, timeout=40)
print('笔记本桌面检查:', r.stdout.decode('gbk', 'replace').strip(), r.stderr.decode('gbk', 'replace').strip()[:200])

r = subprocess.run(['scp', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=no',
                    '-o', 'UserKnownHostsFile=NUL',
                    local, 'SKDD@192.168.5.184:C:/Users/SKDD/Desktop/查看台式机传感器.bat'],
                   capture_output=True, timeout=60)
print('scp rc =', r.returncode, r.stderr.decode('gbk', 'replace').strip()[:300])

r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                    'SKDD@192.168.5.184',
                    'Get-ChildItem "$env:USERPROFILE\\Desktop" -Filter "*.bat" | Select-Object Name,Length | Format-Table -AutoSize | Out-String'],
                   capture_output=True, timeout=40)
print('笔记本桌面 bat：')
print(r.stdout.decode('gbk', 'replace').strip())
