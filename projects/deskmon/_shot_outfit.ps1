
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
