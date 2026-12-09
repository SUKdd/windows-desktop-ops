# -*- coding: utf-8 -*-
"""家庭桌面一键部署：台式机 → 老笔记本（SKDD@192.168.5.184）。

子命令：
  main       部署看板+游戏+23:58关机任务，并实测问答链路、截屏验证
  game-shot  在笔记本上打开游戏并截屏拉回
  cleanup    清掉远端临时文件
用法：python _deploy_family.py main
"""
import base64
import os
import subprocess
import sys
import time
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
sys.path.insert(0, WS)
import _rssh  # noqa: E402  (工作区根目录的 SSH/SCP 带重试封装)

# _rssh 默认读的 known_hosts 存着笔记本重装 SSH 前的旧指纹，会硬报
# HOST KEY CHANGED；这里换成 NUL（和其他部署脚本一致，跳过指纹校验）。
for _i, _o in enumerate(_rssh.OPTS):
    if _o.startswith("UserKnownHostsFile="):
        _rssh.OPTS[_i] = "UserKnownHostsFile=NUL"

HOST = "SKDD@192.168.5.184"
R_HOME = "C:/Users/SKDD"
R_BOARD = R_HOME + "/FamilyBoard"
R_GAME = R_HOME + "/YayaGame"
R_DESKTOP = R_HOME + "/Desktop"
STARTUP = (R_HOME + "/AppData/Roaming/Microsoft/Windows/Start Menu/"
           "Programs/Startup")

GAME_SRC = r"D:\天气数据集\Game for my sister\beta 6.5 期中版 - 副本"
PY312 = r"C:\Program Files\Python312\python.exe"
# 游戏 js/ai.js 内置的 OpenRouter 免费问答 Key（与游戏保持一致，用于部署后实测）
OR_KEY = "<REDACTED>"

L_SHOT = os.path.join(HERE, "_laptop_board_shot.png")
L_GAME_SHOT = os.path.join(HERE, "_laptop_game_shot.png")


def ssh(cmd, timeout=180):
    return _rssh.ssh(cmd, timeout=timeout)


def ssh_out(cmd, timeout=180):
    out = _rssh.ssh(cmd, timeout=timeout)
    return out if out else ""


def ssh_ps(ps_script, timeout=180):
    """PowerShell -EncodedCommand：中文/空格/引号都不会被传输层破坏。"""
    b64 = base64.b64encode(ps_script.encode("utf-16-le")).decode("ascii")
    out = _rssh.ssh("powershell -NoProfile -EncodedCommand " + b64,
                    timeout=timeout)
    return out if out else ""


def write_gbk(name, text):
    p = os.path.join(HERE, name)
    with open(p, "w", encoding="gbk", newline="\r\n") as f:
        f.write(text)
    return p


def push(local, remote):
    ok = _rssh.scp(local, remote)
    print("  push %s -> %s : %s" % (os.path.basename(local), remote,
                                    "OK" if ok else "FAIL"))
    return ok


def pull(remote, local):
    """从笔记本拉文件回来（_rssh.scp 只支持推送方向）。"""
    if os.path.exists(local):
        os.remove(local)
    args = [_rssh.SCP] + _rssh.OPTS + [
        "%s:%s" % (_rssh.HOST, remote), local.replace("\\", "/")]
    try:
        r = subprocess.run(args, capture_output=True, timeout=120,
                           stdin=subprocess.DEVNULL)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return False


def detect_env():
    ps = ("$e86 = Test-Path 'C:\\Program Files (x86)\\Microsoft\\Edge\\"
          "Application\\msedge.exe'\n"
          "$e64 = Test-Path 'C:\\Program Files\\Microsoft\\Edge\\"
          "Application\\msedge.exe'\n"
          "$py = Test-Path 'C:\\Program Files\\Python312\\python.exe'\n"
          "'HOST=' + $env:COMPUTERNAME\n"
          "'E86=' + $e86\n'E64=' + $e64\n'PY=' + $py\n")
    out = ssh_ps(ps) or ""
    host = "DESKTOP-HRJVEKE" if "HOST=DESKTOP-HRJVEKE" in out else "?"
    edge = None
    if "E86=True" in out:
        edge = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    elif "E64=True" in out:
        edge = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
    has_py = "PY=True" in out
    print("  hostname=%s edge=%s py312=%s" % (host, edge or "MISSING", has_py))
    return host, edge, has_py


def make_board_bats(edge):
    board_bat = write_gbk("_lap_board.bat", (
        "@echo off\r\n"
        "chcp 936 >nul\r\n"
        "title 家庭桌面\r\n"
        'start "" "{EDGE}" --app="file:///C:/Users/SKDD/FamilyBoard/index.html"'
        " --start-maximized --no-first-run --no-default-browser-check\r\n"
    ).replace("{EDGE}", edge))
    # 游戏服务：pythonw 跑 _server8124.py（只绑 127.0.0.1，不触发防火墙弹窗）
    # 注意：端口用 8124 —— 笔记本 8123 上有杀不掉的僵尸 pythonw 占着，必须避开
    game_bat = write_gbk("_lap_game.bat", (
        "@echo off\r\n"
        "chcp 936 >nul\r\n"
        "title 妹妹的游戏\r\n"
        r'set "PYW=C:\Program Files\Python312\pythonw.exe"' + "\r\n"
        'if not exist "%PYW%" set "PYW=pythonw"\r\n'
        "netstat -ano | findstr /c::8124 >nul 2>&1\r\n"
        r'if errorlevel 1 start "yaya-server" /min "%PYW%"'
        r' "C:\Users\SKDD\YayaGame\_server8124.py"' + "\r\n"
        "timeout /t 2 >nul\r\n"
        'start "" "{EDGE}" --use-fake-ui-for-media-stream'
        ' "http://localhost:8124/index.html"\r\n'
    ).replace("{EDGE}", edge))
    return board_bat, game_bat


def make_shot_scripts(edge, game):
    """交互桌面启动 + 截屏（PowerShell CopyFromScreen）。"""
    target_bat = R_HOME.replace("/", "\\") + (
        r"\Desktop\家庭桌面.bat" if not game else r"\Desktop\妹妹游戏.bat")
    shot_bat = write_gbk("_fam_shot.bat",
                         '@echo off\r\npowershell -NoProfile -ExecutionPolicy'
                         ' Bypass -File "C:\\Users\\SKDD\\_fam_shot.ps1"\r\n')
    ps1 = r'''
$log  = 'C:\Users\SKDD\_fam_shot.log'
$shot = 'C:\Users\SKDD\_fam_shot.png'
$edge = '%(edge)s'
$bat  = '%(target)s'
function W($m) { ($m | Out-String).TrimEnd() | Out-File -FilePath $log -Append -Encoding utf8 }
'BEGIN' | Out-File -FilePath $log -Encoding utf8
try {
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -AssemblyName System.Drawing
    $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
    W ('SCREEN=' + $b.Width + 'x' + $b.Height)
    Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*%(mark)s*' } |
      ForEach-Object { W ('KILL-OLD=' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 800
    Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', ('"' + $bat + '"') -WindowStyle Hidden
    W ('LAUNCHED=' + $bat)
    Start-Sleep -Seconds %(wait)s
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
''' % {"edge": edge, "target": target_bat,
       "mark": "FamilyBoard" if not game else "localhost:8124",
       "wait": 12 if not game else 20}
    ps1_path = os.path.join(HERE, "_fam_shot.ps1")
    with open(ps1_path, "wb") as f:
        f.write(b"\xef\xbb\xbf" + ps1.replace("\n", "\r\n").encode("utf-8"))
    return shot_bat, ps1_path


def take_screenshot(edge, game, local_png, label):
    shot_bat, ps1_path = make_shot_scripts(edge, game)
    TASK = "FamShot" if not game else "FamGameShot"
    push(shot_bat, R_HOME + "/_fam_shot.bat")
    push(ps1_path, R_HOME + "/_fam_shot.ps1")
    ps = ("$a = New-ScheduledTaskAction -Execute 'C:\\Users\\SKDD\\_fam_shot.bat'\n"
          "$p = New-ScheduledTaskPrincipal -UserId $env:USERNAME "
          "-LogonType Interactive\n"
          "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries "
          "-DontStopIfGoingOnBatteries\n"
          "Unregister-ScheduledTask -TaskName '%s' -Confirm:$false "
          "-ErrorAction SilentlyContinue\n"
          "Register-ScheduledTask -TaskName '%s' -Action $a -Principal $p "
          "-Settings $s -Force | Out-Null\n"
          "Start-ScheduledTask -TaskName '%s'\n"
          "'TASK_STARTED'\n" % (TASK, TASK, TASK))
    out = ssh_ps(ps)
    print("  task:", " ".join((out or "").split())[-40:])
    png = False
    for i in range(14):
        time.sleep(3)
        pull(R_HOME + "/_fam_shot.log", os.path.join(HERE, "_fam_shot.log"))
        try:
            logtxt = open(os.path.join(HERE, "_fam_shot.log"),
                          encoding="utf-8-sig", errors="replace").read()
        except OSError:
            logtxt = ""
        print("  %2ds: %s" % ((i + 1) * 3, " ".join(logtxt.split())[:90]))
        if "DONE" in logtxt:
            png = pull(R_HOME + "/_fam_shot.png", local_png)
            break
    ssh_ps("Unregister-ScheduledTask -TaskName '%s' -Confirm:$false "
           "-ErrorAction SilentlyContinue" % TASK)
    print("  %s 截图: %s (%s)" % (
        label, "OK" if png else "FAIL",
        str(os.path.getsize(local_png)) if os.path.exists(local_png) else "-"))
    return png


def zip_game(dest):
    exclude_dirs = {"node_modules", "outputs", "_au_backups", ".workbuddy",
                    ".workbuddy-ai", ".idea", "__pycache__", "_laptop_games"}
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(GAME_SRC):
            rel = os.path.relpath(root, GAME_SRC)
            top = "" if rel == "." else rel.split(os.sep)[0]
            if top and (top.startswith("_") or top.startswith(".")
                        or top in exclude_dirs):
                dirs[:] = []
                continue
            dirs[:] = [d for d in dirs
                       if not d.startswith("_") and not d.startswith(".")
                       and d not in exclude_dirs]
            for f in files:
                if f.startswith("_") or f.endswith((".zip", ".log", ".pkl")):
                    continue
                if f in ("package.json", "package-lock.json"):
                    continue
                z.write(os.path.join(root, f),
                        os.path.relpath(os.path.join(root, f), GAME_SRC))
    print("  zip %s: %.1f MB" % (dest, os.path.getsize(dest) / 1048576))


def step_board(edge):
    print("== 1) 家庭看板文件 ==")
    ssh("cmd /c if not exist C:\\Users\\SKDD\\FamilyBoard mkdir "
        "C:\\Users\\SKDD\\FamilyBoard")
    for f in ("index.html", "styles.css", "app.js"):
        push(os.path.join(HERE, f), R_BOARD + "/" + f)

    print("== 2) 桌面入口 + 开机自启 ==")
    board_bat, game_bat = make_board_bats(edge)
    push(board_bat, R_DESKTOP + "/家庭桌面.bat")
    push(game_bat, R_DESKTOP + "/妹妹游戏.bat")
    vbs = os.path.join(HERE, "_fam_startup.vbs")
    with open(vbs, "w", encoding="ascii", newline="\r\n") as f:
        f.write("' family board autostart\n"
                'CreateObject("WScript.Shell").Run """%s"" '
                '--app=""file:///C:/Users/SKDD/FamilyBoard/index.html"" '
                '--start-maximized --no-first-run '
                '--no-default-browser-check", 1, False\n' % edge)
    push(vbs, R_HOME + "/_fam_startup.vbs")
    out = ssh_ps("Copy-Item 'C:\\Users\\SKDD\\_fam_startup.vbs' "
                 "'%s\\家庭桌面.vbs' -Force; "
                 "if (Test-Path '%s\\家庭桌面.vbs') {'VBS_OK'} "
                 "else {'VBS_FAIL'}" % (STARTUP, STARTUP))
    print("  startup vbs:", (out or "").strip())

    print("== 3) 页面自检（远端 curl 本地文件不存在，改为确认文件+大小）==")
    out = ssh_ps("Get-ChildItem 'C:\\Users\\SKDD\\FamilyBoard' | "
                 "Select-Object Name,Length | Format-Table -HideTableHeaders "
                 "| Out-String")
    print((out or "").strip())


def step_tasks():
    print("== 4) 计划任务：每天 23:58 关机 ==")
    ps = ("$a = New-ScheduledTaskAction -Execute "
          "'C:\\Windows\\System32\\shutdown.exe' -Argument '/s /f /t 0'\n"
          "$t = New-ScheduledTaskTrigger -Daily -At '23:58'\n"
          "try {\n"
          "  Register-ScheduledTask -TaskName 'FamilyNight2358' -Action $a "
          "-Trigger $t -User 'NT AUTHORITY\\SYSTEM' -RunLevel Highest -Force "
          "| Out-Null\n  'SHUTDOWN_SYS_OK'\n"
          "} catch {\n"
          "  Register-ScheduledTask -TaskName 'FamilyNight2358' -Action $a "
          "-Trigger $t -Force | Out-Null\n  'SHUTDOWN_USER_OK'\n}\n"
          "$q = Get-ScheduledTask -TaskName 'FamilyNight2358' "
          "-ErrorAction SilentlyContinue\n"
          "'STATE=' + $(if ($q) { $q.State } else { 'MISSING' })\n")
    out = ssh_ps(ps) or ""
    print("  ", " ".join(out.split()))


def step_game():
    print("== 5) 游戏同步 ==")
    z = os.path.join(HERE, "yaya_fresh.zip")
    zip_game(z)
    if not push(z, R_HOME + "/yaya_fresh.zip"):
        return False
    out = ssh_ps("Expand-Archive -Force -LiteralPath "
                 "'C:\\Users\\SKDD\\yaya_fresh.zip' "
                 "-DestinationPath 'C:\\Users\\SKDD\\YayaGame'; "
                 "if (Test-Path 'C:\\Users\\SKDD\\YayaGame\\index.html') "
                 "{'GAME_OK'} else {'GAME_FAIL'}", timeout=300)
    print("  解压:", (out or "").strip())
    return "GAME_OK" in (out or "")


def step_ai_check():
    """从笔记本实测游戏问答链路（OpenRouter 免费 Key + 免费模型）。"""
    print("== 6) 游戏问答链路实测（笔记本 → OpenRouter）==")
    ps = (
        "$h = @{ Authorization = 'Bearer " + OR_KEY + "'; "
        "'Content-Type' = 'application/json' }\n"
        "$b = '{\"model\":\"stealth/space-bunny-alpha\",\"messages\":"
        "[{\"role\":\"user\",\"content\":\"Reply with exactly: AI_OK\"}],"
        "\"max_tokens\":20}'\n"
        "try { $r = Invoke-RestMethod -Uri "
        "'https://openrouter.ai/api/v1/chat/completions' -Method Post "
        "-Headers $h -Body $b -TimeoutSec 60; "
        "'AI_RESULT=' + $r.choices[0].message.content } "
        "catch { 'AI_FAIL=' + $_.Exception.Message }"
    )
    out = ssh_ps(ps, timeout=120)
    print("  ", (out or "").strip()[:200])
    return "AI_OK" in (out or "")


def step_cleanup():
    print("== 7) 清理远端临时文件 ==")
    ssh("cmd /c del /q C:\\Users\\SKDD\\_fam_probe.bat "
        "C:\\Users\\SKDD\\_fam_shot.bat C:\\Users\\SKDD\\_fam_shot.ps1 "
        "C:\\Users\\SKDD\\_fam_shot.log C:\\Users\\SKDD\\_fam_shot.png "
        "C:\\Users\\SKDD\\_fam_startup.vbs C:\\Users\\SKDD\\yaya_fresh.zip "
        "C:\\Users\\SKDD\\_fam_probe.txt")
    for f in ("_fam_shot.log", "yaya_fresh.zip"):
        p = os.path.join(HERE, f)
        if os.path.exists(p):
            os.remove(p)
    print("  done")


def main():
    print("== 0) 环境探测 ==")
    host, edge, has_py = detect_env()
    if not edge:
        print("笔记本上没找到 Edge，无法继续")
        return 1
    if "DESKTOP-HRJVEKE" not in host:
        print("警告：主机名不是 DESKTOP-HRJVEKE，确认连的是对的机器")

    step_board(edge)
    step_tasks()
    if not step_game():
        print("游戏同步失败")
    step_ai_check()
    take_screenshot(edge, False, L_SHOT, "看板")
    step_cleanup()
    print("全部完成")
    return 0


def game_shot():
    _, edge, _ = detect_env()
    take_screenshot(edge, True, L_GAME_SHOT, "游戏")


def cleanup():
    step_cleanup()


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "main"
    rc = {"main": main, "game-shot": game_shot,
          "cleanup": cleanup}[action]()
    sys.exit(rc or 0)
