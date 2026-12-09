# -*- coding: utf-8 -*-
"""在笔记本上打开今日穿搭页 -> 截屏 -> 拉回本地检查。"""
import os
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEY = HERE / '_keys' / 'id_wb'
HOST = 'SKDD@192.168.5.184'
SSH = ['-i', str(KEY), '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
       '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']
REMOTE_SHOT = r'C:\Users\SKDD\_deskmon_outfit_shot.png'
LOCAL_SHOT = HERE / '_laptop_outfit_shot.png'

PS1 = r'''
$ErrorActionPreference = 'Continue'
$py  = 'C:\Program Files\Python312\python.exe'
$gui = 'C:\Users\SKDD\DeskMon\deskmon_gui.py'
$shot = 'C:\Users\SKDD\_deskmon_outfit_shot.png'
if (Test-Path $shot) { Remove-Item $shot -Force }

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$env:PYTHONIOENCoding = 'utf-8'
$env:PYTHONUTF8 = '1'
$env:DESKMON_URL = 'http://127.0.0.1:8777/data'

$cmd = 'set PYTHONIOENCODING=utf-8 & set PYTHONUTF8=1 & "' + $py + '" "' + $gui + '" --tab outfit --no-rotate'
$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $cmd -PassThru
Write-Output ('GUI_PID=' + $p.Id)
Start-Sleep -Seconds 8

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
$bmp.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ('SAVED=' + (Test-Path $shot))

Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*deskmon_gui*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
Write-Output 'CLEANED'
'''


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


ps1_path = HERE / '_shot_outfit.ps1'
ps1_path.write_bytes(b'\xef\xbb\xbf' + PS1.replace('\n', '\r\n').encode('utf-8'))

print('1) push ps1')
o, e, rc = run(['scp'] + SSH + [str(ps1_path), '%s:/C:/Users/SKDD/_shot_outfit.ps1' % HOST])
print('rc', rc, e[-200:])

print('2) remote GUI + screenshot')
o, e, rc = run(['ssh'] + SSH + [HOST,
                r'cmd /c powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\SKDD\_shot_outfit.ps1'],
               timeout=240)
print(o)
if e:
    print('stderr', e[:500])

if LOCAL_SHOT.exists():
    LOCAL_SHOT.unlink()
print('3) pull shot')
o, e, rc = run(['scp'] + SSH + ['%s:/C:/Users/SKDD/_deskmon_outfit_shot.png' % HOST, str(LOCAL_SHOT)])
print('rc', rc, e[-200:])
print('local', LOCAL_SHOT.exists(),
      LOCAL_SHOT.stat().st_size if LOCAL_SHOT.exists() else 0)
if LOCAL_SHOT.exists():
    from PIL import Image
    print('size', Image.open(LOCAL_SHOT).size)
