# -*- coding: utf-8 -*-
"""Capture the laptop's real screen right now, without launching anything.

Needed because a screenshot only shows the interactive desktop when it is
taken from the console session, so it goes through a temporary scheduled task.
A plain SSH screenshot would capture session 0 instead.
"""
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_on_laptop as s

TASK = 'DeskMonShotNow'
R_BAT = r'C:\Users\SKDD\_deskmon_shot.bat'
R_PS1 = r'C:\Users\SKDD\_deskmon_shot.ps1'
S_SHOT = 'C:/Users/SKDD/_deskmon_now.png'

BAT = ('@echo off\r\n'
       'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\Users\\SKDD\\_deskmon_shot.ps1"\r\n')

PS1 = '''
$shot = 'C:\\Users\\SKDD\\_deskmon_now.png'
$log  = 'C:\\Users\\SKDD\\_deskmon_shot.log'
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
'''


def main():
    target = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / '_laptop_now.png'
    bat = HERE / '_deskmon_shot.bat'
    ps1 = HERE / '_deskmon_shot.ps1'
    bat.write_text(BAT, encoding='gbk', newline='')
    ps1.write_bytes(b'\xef\xbb\xbf' + PS1.replace('\n', '\r\n').encode('utf-8'))

    assert s.push(str(bat), '/C:/Users/SKDD/_deskmon_shot.bat')[2] == 0
    assert s.push(str(ps1), '/C:/Users/SKDD/_deskmon_shot.ps1')[2] == 0

    s.ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    out, err, rc = s.ssh('cmd /c schtasks /create /tn %s /tr "%s" /sc once /st 00:00 /f /it'
                         % (TASK, R_BAT))
    assert rc == 0, (out, err)
    out, err, rc = s.ssh('cmd /c schtasks /run /tn %s' % TASK)
    assert rc == 0, (out, err)
    time.sleep(6)

    log_local = HERE / '_laptop_shot_now.log'
    s.pull('C:/Users/SKDD/_deskmon_shot.log', str(log_local))
    if log_local.exists():
        print('--- remote log ---')
        print(log_local.read_text(encoding='utf-8-sig', errors='replace').strip())

    if target.exists():
        target.unlink()
    out, err, rc = s.pull(S_SHOT, str(target))
    s.ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    if rc != 0:
        print('scp failed:', err)
        return 1
    print('saved', target, target.stat().st_size)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
