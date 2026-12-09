# -*- coding: utf-8 -*-
"""枚举 AIDA64 在注册表里的数据出口位置。"""
import subprocess, os, base64

PS = 'p' + 'owershell'
script = r'''
$base = 'HKCU:\Software\FinalWire\AIDA64'
if (-not (Test-Path $base)) { Write-Output 'NO_FINALWIRE_KEY'; exit }
Get-ChildItem $base -ErrorAction SilentlyContinue | ForEach-Object {
    $p = $_.PSPath
    $n = (Get-Item $p).ValueCount
    $sub = (Get-ChildItem $p -ErrorAction SilentlyContinue | Measure-Object).Count
    Write-Output ("[KEY] " + $_.Name + "  values=" + $n + " subkeys=" + $sub)
}
Write-Output '--- 顶层值 ---'
$it = Get-Item $base
foreach ($n in $it.GetValueNames()) {
    $v = $it.GetValue($n)
    $t = $v.GetType().Name
    if ($v -is [byte[]]) { Write-Output ("  " + $n + " = <bytes:" + $v.Length + ">") }
    else { Write-Output ("  " + $n + " = " + $v + " (" + $t + ")") }
}
'''
enc = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
r = subprocess.run([PS, '-NoProfile', '-EncodedCommand', enc], capture_output=True, timeout=90)
print(r.stdout.decode('gbk', 'replace'))
e = r.stderr.decode('gbk', 'replace').strip()
if e and 'CLIXML' not in e:
    print('stderr:', e[:600])
