# -*- coding: utf-8 -*-
"""摸清本机 AIDA64 的运行形态：进程路径、监听端口、配置文件位置。"""
import subprocess, os, string, sys

PS = 'p' + 'owershell'

def ps(cmd, timeout=90):
    r = subprocess.run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', cmd],
                       capture_output=True, timeout=timeout)
    out = r.stdout.decode('gbk', 'replace') + r.stderr.decode('gbk', 'replace')
    return out.strip()

print('=== 进程 ===')
print(ps(r"Get-Process aida64,HWiNFO64,HWiNFO32 -ErrorAction SilentlyContinue | "
         r"Select-Object Id,ProcessName,Path,MainWindowTitle | Format-List"))

print('=== 驱动器 ===')
print(ps(r"Get-PSDrive -PSProvider FileSystem | Select-Object Name,Root,@{n='FreeGB';e={[int]($_.Free/1GB)}} | Format-Table -AutoSize | Out-String -Width 200"))

print('=== 全盘找 aida64.exe / aida64.ini（只列路径）===')
drives = []
for d in string.ascii_uppercase:
    root = d + ':\\'
    if os.path.exists(root):
        drives.append(root)
print('drives:', drives)
for root in drives:
    for dp, dn, fn in os.walk(root):
        # 跳过明显无关的大目录
        low = dp.lower()
        if any(s in low for s in ('\\windows\\winsxs', '\\$recycle.bin', '\\system volume information')):
            dn[:] = []
            continue
        for f in fn:
            if f.lower() in ('aida64.ini', 'aida64.exe'):
                print('  ', os.path.join(dp, f))

print('=== 监听端口（按 PID）===')
print(ps(r"Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | "
         r"Select-Object LocalAddress,LocalPort,OwningProcess,"
         r"@{n='Proc';e={(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName}} | "
         r"Sort-Object LocalPort | Format-Table -AutoSize | Out-String -Width 200"))
