# Grab the laptop screen over SSH and put it into the clipboard.
# Usage: double-click 笔记本截图.bat   (or: powershell -STA -File laptop-shot.ps1)

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$localPs = Join-Path $here 'laptop-capture.ps1'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$out = Join-Path $here ('laptop-shot-' + $ts + '.png')

$cap = @'
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$out = Join-Path $env:TEMP 'laptop-shot.png'
$vs = [System.Windows.Forms.SystemInformation]::VirtualScreen
$bmp = New-Object System.Drawing.Bitmap($vs.Width, $vs.Height)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($vs.Left, $vs.Top, 0, 0, $bmp.Size)
$bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png)
$g.Dispose()
$bmp.Dispose()
Write-Output ('saved=' + $out)
'@

Write-Host '[1/4] writing capture script...'
Set-Content -Path $localPs -Value $cap -Encoding ASCII

Write-Host '[2/4] pushing capture script to the laptop...'
& 'C:\Windows\System32\OpenSSH\scp.exe' -o BatchMode=yes $localPs 'laptop:C:/Users/Administrator/laptop-capture.ps1'
if ($LASTEXITCODE -ne 0) { Write-Host '  FAILED: cannot push to the laptop.'; Remove-Item $localPs -Force -ErrorAction SilentlyContinue; exit 1 }

Write-Host '[3/4] capturing the laptop screen...'
& 'C:\Windows\System32\OpenSSH\ssh.exe' -o BatchMode=yes laptop 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\Administrator\laptop-capture.ps1'
if ($LASTEXITCODE -ne 0) { Write-Host '  FAILED: remote capture failed.'; Remove-Item $localPs -Force -ErrorAction SilentlyContinue; exit 1 }

Write-Host '[4/4] fetching screenshot and copying it to the clipboard...'
& 'C:\Windows\System32\OpenSSH\scp.exe' -o BatchMode=yes 'laptop:C:/Users/Administrator/AppData/Local/Temp/laptop-shot.png' $out
if ($LASTEXITCODE -ne 0) { Write-Host '  FAILED: cannot fetch the screenshot.'; Remove-Item $localPs -Force -ErrorAction SilentlyContinue; exit 1 }

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$img = [System.Drawing.Image]::FromFile($out)
[System.Windows.Forms.Clipboard]::SetImage($img)
$img.Dispose()

Remove-Item $localPs -Force -ErrorAction SilentlyContinue

Write-Host ''
Write-Host '  OK - screenshot saved to:'
Write-Host ('  ' + $out)
Write-Host ''
Write-Host '  It is already in your clipboard - just press Ctrl+V.'
