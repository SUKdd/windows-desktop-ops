# -*- coding: utf-8 -*-
"""查：当前用户是不是管理员、AIDA64 的 exe 是不是要求提权、能不能直接拉起来。"""
import subprocess

AIDA = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.exe'


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                       capture_output=True)
    return (r.stdout or b'').decode('gbk', 'replace').strip()


print('== 我是谁 / 是不是管理员 ==')
print(ps('whoami'))
print('管理员?', ps(
    '([Security.Principal.WindowsPrincipal]'
    '[Security.Principal.WindowsIdentity]::GetCurrent())'
    '.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)'))
print('组成员:', ps(
    '([Security.Principal.WindowsIdentity]::GetCurrent()).Groups | '
    'ForEach-Object { try { $_.Translate([Security.Principal.NTAccount]).Value } '
    'catch {} }')[:600])

print('\n== AIDA64 目录内容 ==')
print(ps("Get-ChildItem 'C:\\Program Files (x86)\\FinalWire\\AIDA64 Extreme' "
         "-Filter '*.exe' | Select-Object Name,Length | Format-Table -AutoSize"))

print('\n== AIDA64 exe 清单里要求的执行级别 ==')
print(ps(
    "$p='%s'; "
    "$bytes=[IO.File]::ReadAllBytes($p); "
    "$txt=[Text.Encoding]::ASCII.GetString($bytes); "
    "if($txt -match 'requireAdministrator'){'requireAdministrator (要提权)'}"
    "elseif($txt -match 'highestAvailable'){'highestAvailable'}"
    "elseif($txt -match 'asInvoker'){'asInvoker (不用提权)'}"
    "else{'(清单里没读到，可能嵌在资源里)'}" % AIDA))

print('\n== 直接 Start-Process 试试 ==')
print(ps("try { $p = Start-Process -FilePath '%s' -PassThru; "
         "'PID=' + $p.Id } catch { 'ERR: ' + $_.Exception.Message }" % AIDA))

import time  # noqa: E402
time.sleep(6)
print('\n== 起来了吗 ==')
print(ps("Get-Process -Name aida64 -ErrorAction SilentlyContinue | "
         "ForEach-Object { 'PID=' + $_.Id + ' 会话=' + $_.SessionId }")
      or '(没起来)')
