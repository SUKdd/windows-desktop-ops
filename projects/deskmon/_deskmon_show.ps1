
$log  = 'C:\Users\SKDD\_deskmon_show.log'
$diag = 'C:\Users\SKDD\_deskmon_diag.txt'
$shot = 'C:\Users\SKDD\_deskmon_show.png'
$py   = 'C:\Program Files\Python312\python.exe'
$tui  = 'C:\Users\SKDD\DeskMon\deskmon_gui.py'

function W($m) { (($m | Out-String).TrimEnd()) | Out-File -FilePath $log -Append -Encoding utf8 }

# 第一件事就把日志建起来：后面任何一步炸了，至少知道它跑到了这里
'BEGIN' | Out-File -FilePath $log -Encoding utf8
# Keep existing capture files; a successful run overwrites them.

try {
    W ('SESSION=' + [System.Diagnostics.Process]::GetCurrentProcess().SessionId)

    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    W 'ASSEMBLIES-OK'

    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    W ('SCREEN=' + $b.ToString())

    # 先杀掉可能残留的旧看板，避免叠窗口
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*deskmon_tui*' } |
      ForEach-Object { W ('KILL-OLD=' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-Process cmd -ErrorAction SilentlyContinue |
      Where-Object { $_.MainWindowTitle -like '*DESKMON*' } |
      ForEach-Object { W ('KILL-CMD=' + $_.Id); Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 800


    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*deskmon_gui.py*' } |
      ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    $guiPython = 'C:\Program Files\Python312\pythonw.exe'
    $p = Start-Process -FilePath $guiPython -ArgumentList $tui, '--tab', 'weather', '--no-rotate' -PassThru -RedirectStandardOutput 'C:\Users\SKDD\DeskMon\gui_stdout.log' -RedirectStandardError 'C:\Users\SKDD\DeskMon\gui_stderr.log'
    W ('GUI_PID=' + $p.Id)
    Start-Sleep -Seconds 10

    W ('GUI_RUNNING=' + (-not $p.HasExited))
    # Hide this script's own console window, otherwise it appears in
    # the capture as a large black rectangle on top of the dashboard.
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
    W ('FATAL: ' + $_.Exception.ToString())
}
W 'DONE'
