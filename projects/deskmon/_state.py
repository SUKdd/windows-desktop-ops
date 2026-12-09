# -*- coding: utf-8 -*-
"""看台式机现在的状态：开机多久了、DeskMon 服务还在不在、AIDA64 装在哪。"""
import datetime
import subprocess


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                       capture_output=True)
    return (r.stdout or b'').decode('gbk', 'replace').strip()


print('现在      :', datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
print('上次开机  :', ps('(Get-CimInstance Win32_OperatingSystem).LastBootUpTime'))
print()
print('== python 进程 ==')
print(ps("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
         "ForEach-Object { $_.ProcessId.ToString() + '  ' + $_.CommandLine }"))
print()
print('== AIDA64 进程 ==')
print(ps("Get-Process -Name 'aida64' -ErrorAction SilentlyContinue | "
         "ForEach-Object { $_.Id.ToString() + '  ' + $_.Path }") or '(没在跑)')
print()
print('== AIDA64 安装目录 ==')
print(ps("Get-ChildItem 'C:\\Program Files (x86)\\FinalWire' "
         "-ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName") or '(没找到)')
print()
print('== AIDA64 快捷方式 ==')
print(ps("Get-ChildItem 'C:\\ProgramData\\Microsoft\\Windows\\Start Menu' -Recurse "
         "-Filter '*AIDA*' -ErrorAction SilentlyContinue | "
         "Select-Object -ExpandProperty FullName") or '(没找到)')
print()
print('== 当前登录用户 ==')
print(ps('whoami'))
print()
print('== 端口 8777 ==')
print(ps("Get-NetTCPConnection -LocalPort 8777 -State Listen "
         "-ErrorAction SilentlyContinue | "
         "ForEach-Object { $_.LocalAddress + ':' + $_.LocalPort + ' PID=' + $_.OwningProcess }")
      or '(没在监听)')
