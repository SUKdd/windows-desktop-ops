# -*- coding: utf-8 -*-
"""在笔记本**真正的交互桌面**上打开终端看板，并截屏证明。

== 为什么不能用普通的 SSH 启动 ==
SSH 登进去起的进程落在「会话 0」，那是看不见的虚拟桌面 —— 之前截出来
全白就是这个原因。要用 `schtasks /create ... /it` 建一个「只在用户登录时
运行」的计划任务，`/run` 之后窗口才出现在 console 会话里，用户肉眼可见。

== 踩过的两个坑 ==
1. **`/tr` 里别嵌套引号**：`/tr "cmd /c powershell -File xxx.ps1"` 看着没问题，
   但外层 PowerShell 会先把引号剥掉，schtasks 实际只收到 `cmd` 一个词 ——
   任务照样报「成功创建」，跑起来却是空转，日志一个字都没有。
   → 解法：把要跑的东西写成 **.bat**，`/tr` 只给一个不带空格的路径。
2. **别用 `ssh host 'cmd /c type 文件'` 读文件**：外层 PowerShell 会把
   `(...)` 当子表达式先求值，把文件内容塞进命令行，报出来的错完全误导人。
   → 解法：读文件一律用 **scp 拉回来**。

用法：
    python show_on_laptop.py            # 开看板 + 截屏 + 拉回本地 + 关掉
    python show_on_laptop.py --keep     # 截完屏不关，留着让用户看
    python show_on_laptop.py --close    # 只关掉笔记本上的看板
"""
import argparse
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
TASK = 'DeskMonShow'

R_BAT = r'C:\Users\SKDD\_deskmon_show.bat'
R_PS1 = r'C:\Users\SKDD\_deskmon_show.ps1'
# ⚠ 下面这三个是给 scp 用的：**必须正斜杠**。
# scp 会把远端路径里的反斜杠当转义符，`C:\Users\...` 会被吃掉字母，
# 结果就是「文件明明在、却 stat 不到」，很容易误判成"脚本没跑"。
S_LOG = 'C:/Users/SKDD/_deskmon_show.log'
S_SHOT = 'C:/Users/SKDD/_deskmon_show.png'
S_DIAG = 'C:/Users/SKDD/_deskmon_diag.txt'

L_SHOT = os.path.join(HERE, '_laptop_shot.png')
L_LOG = os.path.join(HERE, '_laptop_show.log')
L_DIAG = os.path.join(HERE, '_laptop_diag.txt')

# .bat 必须是 GBK + CRLF（中文 Windows 的控制台代码页是 936）
BAT = r'''@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\SKDD\_deskmon_show.ps1"
'''

# .ps1 必须是 UTF-8 **带 BOM**，否则 PS 5.1 按 GBK 读，中文全乱 + 一堆假语法错
PS1 = r'''
$log  = 'C:\Users\SKDD\_deskmon_show.log'
$diag = 'C:\Users\SKDD\_deskmon_diag.txt'
$shot = 'C:\Users\SKDD\_deskmon_show.png'
$py   = 'C:\Program Files\Python312\python.exe'
$tui  = 'C:\Users\SKDD\DeskMon\deskmon_tui.py'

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

    # 先跑 --diag 把控制台几何信息落盘（排查「右边被切掉」全靠它），再跑正式看板
    # DESKMON_GEOM：让正式跑的那一次自己把几何信息写下来（--diag 走重定向量不准）
    $cmd = 'chcp 65001 >nul & color 0A & title DESKMON-终端看板'
    $cmd = $cmd + ' & set PYTHONIOENCODING=utf-8 & set DESKMON_GEOM=' + $diag
    $cmd = $cmd + ' & "' + $py + '" "' + $tui + '"'
    $p = Start-Process -FilePath 'cmd.exe' -ArgumentList '/k', $cmd -PassThru
    W ('TUI_PID=' + $p.Id)

    Start-Sleep -Seconds 10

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
'''


def run(args, timeout=180):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def ssh(cmd, timeout=180):
    return run(['ssh'] + SSH_OPTS + [HOST, cmd], timeout)


def push(local, remote):
    return run(['scp'] + SSH_OPTS + [local, '%s:%s' % (HOST, remote)])


def pull(remote, local):
    if os.path.exists(local):
        os.remove(local)
    return run(['scp'] + SSH_OPTS + ['%s:%s' % (HOST, remote),
                                     local.replace('\\', '/')])


def close_all():
    """关掉笔记本上跑着的看板窗口。"""
    ssh('powershell -NoProfile -Command "'
        "Get-CimInstance Win32_Process -Filter \\\"Name='python.exe'\\\" | "
        "Where-Object { $_.CommandLine -like '*deskmon_tui*' } | "
        'ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; '
        "Get-Process cmd -ErrorAction SilentlyContinue | "
        "Where-Object { $_.MainWindowTitle -like '*DESKMON*' } | "
        'ForEach-Object { Stop-Process -Id $_.Id -Force }"')


def main():
    global PS1
    ap = argparse.ArgumentParser()
    ap.add_argument('--gui', action='store_true', help='打开原生图形界面而不是控制台')
    ap.add_argument('--gui-args', default='',
                    help='传给图形界面的额外参数，如 --tab weather')
    ap.add_argument('--keep', action='store_true', help='截完屏不关看板')
    ap.add_argument('--close', action='store_true', help='只关掉笔记本上的看板')
    a = ap.parse_args()

    if a.gui:
        PS1 = PS1.replace("$tui  = 'C:\\Users\\SKDD\\DeskMon\\deskmon_tui.py'", "$tui  = 'C:\\Users\\SKDD\\DeskMon\\deskmon_gui.py'")
        start = PS1.index('    # 先跑 --diag')
        end = PS1.index('    Start-Sleep -Seconds 10', start)
        PS1 = PS1[:start] + r'''
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*deskmon_gui.py*' } |
      ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    $guiPython = 'C:\Program Files\Python312\pythonw.exe'
    $p = Start-Process -FilePath $guiPython -ArgumentList $tui -PassThru -RedirectStandardOutput 'C:\Users\SKDD\DeskMon\gui_stdout.log' -RedirectStandardError 'C:\Users\SKDD\DeskMon\gui_stderr.log'
    W ('GUI_PID=' + $p.Id)
''' + PS1[end:]
        PS1 = PS1.replace(
            '    $bmp = New-Object',
            "    W ('GUI_RUNNING=' + (-not $p.HasExited))\n"
            "    # Hide this script's own console window, otherwise it appears in\n"
            "    # the capture as a large black rectangle on top of the dashboard.\n"
            "    Add-Type -Namespace WbShot -Name Win -MemberDefinition "
            "'[DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr h, int c);"
            " [DllImport(\"kernel32.dll\")] public static extern IntPtr GetConsoleWindow();'\n"
            "    [WbShot.Win]::ShowWindow([WbShot.Win]::GetConsoleWindow(), 0) | Out-Null\n"
            "    Start-Sleep -Milliseconds 500\n"
            "    $bmp = New-Object")
        if a.gui_args:
            extra = ''.join(", '%s'" % part for part in a.gui_args.split() if part)
            PS1 = PS1.replace('-ArgumentList $tui -PassThru',
                              '-ArgumentList $tui%s -PassThru' % extra)

    if a.close:
        close_all()
        ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
        print('(已关掉笔记本上的看板)')
        return 0

    # ---- 写本地文件 ----
    local_bat = os.path.join(HERE, '_deskmon_show.bat')
    with open(local_bat, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(BAT)
    local_ps1 = os.path.join(HERE, '_deskmon_show.ps1')
    with open(local_ps1, 'wb') as f:
        f.write(b'\xef\xbb\xbf' + PS1.replace('\n', '\r\n').encode('utf-8'))

    print('--- 1) 推送 bat + ps1 ---')
    print('bat rc =', push(local_bat, '/C:/Users/SKDD/_deskmon_show.bat')[2])
    print('ps1 rc =', push(local_ps1, '/C:/Users/SKDD/_deskmon_show.ps1')[2])

    print('\n--- 2) 建交互式计划任务 ---')
    # /tr 只给一个不带空格的 .bat 路径：引号嵌套会让 schtasks 静默截断动作
    ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    o, e, rc = ssh('cmd /c schtasks /create /tn %s /tr "%s" /sc once /st 00:00 /f /it'
                   % (TASK, R_BAT))
    print('create rc =', rc, (o or e)[:200])

    print('\n--- 3) 触发 ---')
    o, e, rc = ssh('cmd /c schtasks /run /tn %s' % TASK)
    print('run rc =', rc, (o or e)[:200])

    print('\n--- 4) 等它跑完（最多 60 秒，日志用 scp 拉回来读）---')
    log = ''
    for i in range(20):
        time.sleep(3)
        pull(S_LOG, L_LOG)
        if os.path.exists(L_LOG):
            log = open(L_LOG, encoding='utf-8-sig', errors='replace').read()
        if 'DONE' in log:
            print('  %2d 秒: 完成' % ((i + 1) * 3))
            break
        print('  %2d 秒: 日志 %d 字节 %s'
              % ((i + 1) * 3, len(log), ' '.join(log.split())[:100]))
    print('--- 日志 ---')
    print(log.strip() or '(空)')

    print('\n--- 5) 拉回截图 ---')
    pull(S_SHOT, L_SHOT)
    ok = os.path.exists(L_SHOT)
    print('截图 =', ok, os.path.getsize(L_SHOT) if ok else '')

    print('\n--- 5b) 看板报告的控制台几何 ---')
    pull(S_DIAG, L_DIAG)
    if os.path.exists(L_DIAG):
        print(open(L_DIAG, encoding='utf-8', errors='replace').read().strip())
    else:
        print('(没拿到)')

    print('\n--- 6) 清理计划任务 ---')
    ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    print('(ok)')

    if not a.keep:
        print('\n--- 7) 关掉看板（要留着看就加 --keep）---')
        close_all()

    # Preserve remote launchers and diagnostic evidence; no personal-file cleanup.
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
