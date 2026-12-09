# -*- coding: utf-8 -*-
"""在笔记本上起终端看板 -> 截屏 -> 拉回来看渲染效果。"""
import os, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
SHOT_PS1 = r'C:\Users\SKDD\_deskmon_shot.ps1'
SHOT_PNG = r'C:\Users\SKDD\_deskmon_shot.png'
LOCAL_PNG = os.path.join(HERE, '_laptop_shot.png')

# 注意：.ps1 必须带 UTF-8 BOM，否则 PS 5.1 按 GBK 读会出一堆假语法错
PS1 = r'''
$ErrorActionPreference = 'Continue'
$py   = 'C:\Program Files\Python312\python.exe'
$tui  = 'C:\Users\SKDD\DeskMon\deskmon_tui.py'
$shot = 'C:\Users\SKDD\_deskmon_shot.png'
if (Test-Path $shot) { Remove-Item $shot -Force }

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

Write-Output ('SCREEN=' + [System.Windows.Forms.SystemInformation]::VirtualScreen.ToString())

$cmd = 'chcp 65001 >nul & color 0A & mode con: cols=150 lines=48 & set PYTHONIOENCODING=utf-8 & "' + $py + '" "' + $tui + '"'
$p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', $cmd -PassThru
Write-Output ('TUI_PID=' + $p.Id)

Start-Sleep -Seconds 7

$b = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
$bmp.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose(); $bmp.Dispose()
Write-Output ('SAVED=' + (Test-Path $shot))

# 关掉看板
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -like '*deskmon_tui*' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
Write-Output 'CLEANED'
'''


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']

# 写 BOM
with open(os.path.join(HERE, '_shot.ps1'), 'wb') as f:
    f.write(b'\xef\xbb\xbf' + PS1.replace('\n', '\r\n').encode('utf-8'))

print('--- 1) 推送截屏脚本 ---')
o, e, rc = run(['scp'] + SSH_OPTS + [os.path.join(HERE, '_shot.ps1'),
                                     '%s:/C:/Users/SKDD/_deskmon_shot.ps1' % HOST])
print('rc =', rc, e[:200])

print('\n--- 2) 起看板 + 截屏 ---')
o, e, rc = run(['ssh'] + SSH_OPTS + [HOST,
               r'cmd /c powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\SKDD\_deskmon_shot.ps1'],
               timeout=240)
print(o)
if e:
    print('[stderr]', e[:600])

print('\n--- 3) 拉回截图 ---')
if os.path.exists(LOCAL_PNG):
    os.remove(LOCAL_PNG)
o, e, rc = run(['scp'] + SSH_OPTS + ['%s:/C:/Users/SKDD/_deskmon_shot.png' % HOST, LOCAL_PNG])
print('rc =', rc, e[:200])
print('本地文件 =', os.path.exists(LOCAL_PNG),
      os.path.getsize(LOCAL_PNG) if os.path.exists(LOCAL_PNG) else '')

print('\n--- 4) 清理 ---')
run(['ssh'] + SSH_OPTS + [HOST,
    r'cmd /c del "C:\Users\SKDD\_deskmon_shot.ps1" "C:\Users\SKDD\_deskmon_shot.png"'])
print('(ok)')
