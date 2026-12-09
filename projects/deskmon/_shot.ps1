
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
