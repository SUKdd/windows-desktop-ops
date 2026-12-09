
$log  = 'C:\Users\SKDD\_fam_shot.log'
$shot = 'C:\Users\SKDD\_fam_shot.png'
$edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
$bat  = 'C:\Users\SKDD\Desktop\妹妹游戏.bat'
function W($m) { ($m | Out-String).TrimEnd() | Out-File -FilePath $log -Append -Encoding utf8 }
'BEGIN' | Out-File -FilePath $log -Encoding utf8
try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    W ('SCREEN=' + $b.Width + 'x' + $b.Height)
    Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*localhost:8124*' } |
      ForEach-Object { W ('KILL-OLD=' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 800
    Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', ('"' + $bat + '"') -WindowStyle Hidden
    W ('LAUNCHED=' + $bat)
    Start-Sleep -Seconds 20
    Add-Type -Namespace WbShot -Name Win -MemberDefinition '[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c); [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();'
    [WbShot.Win]::ShowWindow([WbShot.Win]::GetConsoleWindow(), 0) | Out-Null
    Start-Sleep -Milliseconds 500
    $bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
    $bmp.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    W ('SAVED=' + (Test-Path $shot))
} catch {
    W ('FATAL: ' + $_.Exception.Message)
}
W 'DONE'
