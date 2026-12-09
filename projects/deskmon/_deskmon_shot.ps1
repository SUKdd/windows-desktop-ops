
$shot = 'C:\Users\SKDD\_deskmon_now.png'
$log  = 'C:\Users\SKDD\_deskmon_shot.log'
'BEGIN' | Out-File -FilePath $log -Encoding utf8
try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    ('SESSION=' + [System.Diagnostics.Process]::GetCurrentProcess().SessionId) | Out-File -FilePath $log -Append -Encoding utf8
    ('SCREEN=' + $b.ToString()) | Out-File -FilePath $log -Append -Encoding utf8
    # Hide this script's own console window, otherwise the capture contains a
    # large black rectangle sitting on top of whatever we are trying to check.
    Add-Type -Namespace WbShot -Name Win -MemberDefinition '[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c); [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();'
    ('CONSOLE_HANDLE=' + [WbShot.Win]::GetConsoleWindow().ToString()) | Out-File -FilePath $log -Append -Encoding utf8
    [WbShot.Win]::ShowWindow([WbShot.Win]::GetConsoleWindow(), 0) | Out-Null
    Start-Sleep -Milliseconds 500
    # Enumerate visible windows from inside the console session, where window
    # titles are actually readable.
    $wins = Get-Process | Where-Object { $_.MainWindowTitle -ne '' } |
        ForEach-Object { $_.Id.ToString() + '=' + $_.ProcessName + ':' + $_.MainWindowTitle }
    ('WINDOWS: ' + ($wins -join ' | ')) | Out-File -FilePath $log -Append -Encoding utf8
    $bmp = New-Object System.Drawing.Bitmap($b.Width, $b.Height)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($b.Left, $b.Top, 0, 0, $bmp.Size)
    $bmp.Save($shot, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    ('SAVED=' + (Test-Path $shot)) | Out-File -FilePath $log -Append -Encoding utf8
} catch {
    ('FATAL: ' + $_.Exception.ToString()) | Out-File -FilePath $log -Append -Encoding utf8
}
'DONE' | Out-File -FilePath $log -Append -Encoding utf8
