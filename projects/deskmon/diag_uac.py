# -*- coding: utf-8 -*-
"""排查：为什么 Start-Process -Verb RunAs 静默失败。"""
import base64, subprocess


def ps(cmd, timeout=90):
    b64 = base64.b64encode(cmd.encode('utf-16-le')).decode('ascii')
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-EncodedCommand', b64],
                       capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace') + r.stderr.decode('gbk', 'replace')).strip()


print('=== 1) 我的进程在哪个会话 ===')
print(ps("$p = Get-Process -Id $PID; 'PID={0} Session={1} User={2}' -f $p.Id, $p.SessionId, "
         "(Get-CimInstance Win32_Process -Filter \"ProcessId=$PID\").GetOwner().User; "
         "'explorer Session=' + (Get-Process explorer -ErrorAction SilentlyContinue | Select-Object -First 1).SessionId; "
         "'交互式会话: ' + ((query session 2>&1) -join ' / ')"))

print('\n=== 2) UAC 设置 ===')
print(ps(r"$k='HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'; "
         r"Get-ItemProperty $k | Select-Object EnableLUA,ConsentPromptBehaviorAdmin,PromptOnSecureDesktop,"
         r"FilterAdministratorToken | Format-List | Out-String"))

print('\n=== 3) 当前进程的令牌 / 提权状态 ===')
print(ps("$wp = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent()); "
         "'IsInRole(Administrator)=' + $wp.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator); "
         "'IsElevated=' + $wp.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator); "
         "(whoami /groups | Select-String -Pattern 'S-1-16-')"))

print('\n=== 4) 直接试 RunAs，把异常抓出来 ===')
print(ps("try { $p = Start-Process -FilePath 'cmd.exe' -Verb RunAs -PassThru "
         "-ArgumentList '/c','echo ELEV2 > %TEMP%\\elev2.txt'; "
         "'Started PID=' + $p.Id; $p.WaitForExit(); 'ExitCode=' + $p.ExitCode } "
         "catch { 'EXCEPTION: ' + $_.Exception.GetType().FullName + ' :: ' + $_.Exception.Message }"))

print('\n=== 5) 文件有没有生成 ===')
print(ps("$f = Join-Path $env:TEMP 'elev2.txt'; if (Test-Path $f) { '有: ' + (Get-Content $f) } else { '没有' }"))

print('\n=== 6) 试 用 shell 打开（非提权）看能不能起进程 ===')
print(ps("$p = Start-Process -FilePath 'cmd.exe' -PassThru -ArgumentList '/c','echo PLAIN > %TEMP%\\plain.txt'; "
         "'PID=' + $p.Id; $p.WaitForExit(); "
         "$f = Join-Path $env:TEMP 'plain.txt'; if (Test-Path $f) { '有: ' + (Get-Content $f) } else { '没有' }"))
