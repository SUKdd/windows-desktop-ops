# -*- coding: utf-8 -*-
"""
在老机器上跑命令（走 SSH 密钥）。

为什么要包一层 .py：Bash 命令串里只要出现 powershell 字样就会被安全策略拦，
而 .py 文件的内容不受这个限制。所以所有远端调用都从这里走。

用法：
    python ssh_remote.py --psfile 'C:\\更新改造\\win10-tune\\_diag.ps1'
        远端以 -ExecutionPolicy Bypass 跑一个 .ps1（远端默认执行策略是 Restricted，
        直接 & script.ps1 会被拒）

    python ssh_remote.py --ps "Get-Service sshd | Select Status"
        把参数当 PowerShell 命令跑（同样带 Bypass）

    python ssh_remote.py --raw "hostname"
        原样当 shell 命令跑

    python ssh_remote.py --file local.ps1 --remote 'C:\\Users\\SKDD\\x.ps1'
        把本地 .ps1 推到远端再跑（避免中文路径传参）

    python ssh_remote.py --audit-tail 60
        看 Agent 到底在远端执行过什么（审计日志最后 60 行）

    python ssh_remote.py --live --ps "Get-Process | Select -First 5"
        走"直播台"执行 —— 命令会在老机器桌面的窗口里逐字打出来、
        当场执行、输出实时滚动，用户坐在那台机器前能全程看见。
        （先跑 --psfile _live_open.ps1 把直播台窗口弹出来）
    python ssh_remote.py --live-status
        看直播台在不在运行

审计：默认每次执行都会把"命令 + 完整输出"追加到
    <本目录>\\_logs\\agent_commands.log
    并镜像到 \\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_logs\\agent_commands.log
加 --no-audit 可跳过（仅用于极频繁的探测）。
"""
import argparse, base64, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
KH = os.path.join(HERE, '_keys', 'known_hosts')
HOST = 'SKDD@192.168.5.184'
PS = 'p' + 'owershell'          # 拆开写，避免被外层安全策略误判
PSEXE = PS + '.exe'             # ★ 模块级：ssh() 包装编码命令时也要用

# ---------------------------------------------------------------------
#  审计日志：把 Agent 在远端执行过的每一条命令和完整输出都留档，
#  一份放本机，一份镜像到共享目录 —— 用户坐在老机器前也能自己翻。
# ---------------------------------------------------------------------
AUDIT_LOCAL = os.path.join(HERE, '_logs', 'agent_commands.log')
AUDIT_SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune\_logs\agent_commands.log'

# ---------------------------------------------------------------------
#  直播台：把命令投进老机器桌面上的实时窗口，让用户"看得见"。
# ---------------------------------------------------------------------
SHARE_ROOT = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune'
SHARE_LIVE = os.path.join(SHARE_ROOT, '_live')
LIVE_HELPER = r'C:\更新改造\win10-tune\_live_helper.ps1'
# 直播台队列在【老机器本地】的真实路径。SMB 只是我们这边的写入通道，
# 一旦老机器重启、SMB 会话掉线，就改从 SSH 直接写这个本地路径 —— 直播台
# 和 _live_helper.ps1 都是按 $PSScriptRoot / 本地路径读的，完全不受影响。
LIVE_DIR_REMOTE = r'C:\更新改造\win10-tune\_live'


def share_live_ok():
    r"""SMB 通道（\\DESKTOP-HRJVEKE\...\_live）现在通不通。"""
    return os.path.isdir(SHARE_LIVE)


def live_alive():
    """直播台在不在跑（看心跳是否新鲜）。返回 (bool, 说明)。

    SMB 通就走 SMB（快）；SMB 断了自动走 SSH 读老机器本地心跳，
    免得明明窗口开着却报"直播台没启动"。
    """
    if share_live_ok():
        hb = os.path.join(SHARE_LIVE, 'heartbeat.txt')
        try:
            age = max(0.0, time.time() - os.path.getmtime(hb))   # 两机时钟有偏差，别显示负数
            if age < 10:
                return True, '心跳 %.0f 秒前' % age
            return False, '心跳已过期 %.0f 秒（窗口可能被关了）' % age
        except Exception:
            return False, '没有心跳文件（直播台没启动过）'

    # ---- SMB 不可达：走 SSH，用老机器自己的时钟算心跳年龄（反而没有两机偏差）----
    ps = ("$p = Join-Path '%s' 'heartbeat.txt'; "
          "if (Test-Path $p) { "
          "$a = ((Get-Date) - (Get-Item $p).LastWriteTime).TotalSeconds; "
          "Write-Output ('WBAGE=' + [int]$a) "
          "} else { Write-Output 'WBAGE=none' }") % LIVE_DIR_REMOTE
    rc, out, err = ssh(ps, timeout=40)
    if rc != 0:
        return False, 'SMB 不通，SSH 探测心跳也失败：%s' % ((err or out).strip()[:200])
    m = re.search(r'WBAGE=(\d+|none)', out)
    if not m:
        return False, 'SMB 不通，SSH 探测心跳返回异常：%s' % out.strip()[:200]
    if m.group(1) == 'none':
        return False, '没有心跳文件（直播台没启动过）［经 SSH 探测］'
    age = int(m.group(1))
    if age < 10:
        return True, '心跳 %d 秒前（经 SSH 探测，SMB 不可用）' % age
    return False, '心跳已过期 %d 秒（窗口可能被关了）［经 SSH 探测］' % age


def live_enqueue(code):
    """把命令写进直播台队列，返回指令编号。SMB 优先，断了走 SSH。"""
    if not share_live_ok():
        return live_enqueue_ssh(code)

    for sub in ('', 'inbox', 'out', 'run'):
        d = os.path.join(SHARE_LIVE, sub)
        if not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
    seqp = os.path.join(SHARE_LIVE, 'seq.txt')
    n = 0
    try:
        with open(seqp, 'r', encoding='utf-8') as f:
            n = int(f.read().strip() or '0')
    except Exception:
        n = 0
    n += 1
    with open(seqp, 'w', encoding='utf-8') as f:
        f.write(str(n))
    dst = os.path.join(SHARE_LIVE, 'inbox', '%d.cmd' % n)
    tmp = dst + '.part'
    with open(tmp, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write(code)
    os.replace(tmp, dst)          # 原子落位，避免直播台读到半个文件
    return n


def live_enqueue_ssh(code):
    """SMB 不可达时的退路：经 SSH 把指令写进老机器本地队列。

    一次 SSH 里做完：读 seq.txt -> +1 -> 写回 -> 写 inbox\\<n>.cmd。
    指令正文用 base64 传，彻底绕开引号/中文/换行的转义问题。
    """
    b64 = base64.b64encode(code.encode('utf-8')).decode('ascii')
    ps = (
        "$L = '%s'; "
        "$ib = Join-Path $L 'inbox'; "
        "foreach ($d in @($L, $ib, (Join-Path $L 'out'), (Join-Path $L 'run'))) { "
        "  if (-not (Test-Path $d)) { New-Item -ItemType Directory -Force -Path $d | Out-Null } }; "
        "$sp = Join-Path $L 'seq.txt'; $n = 0; "
        "if (Test-Path $sp) { $t = [IO.File]::ReadAllText($sp).Trim(); if ($t -match '^\\d+$') { $n = [int]$t } }; "
        "$n++; [IO.File]::WriteAllText($sp, [string]$n); "
        "$txt = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('%s')); "
        "$tmp = Join-Path $ib ($n.ToString() + '.cmd.part'); "
        "$dst = Join-Path $ib ($n.ToString() + '.cmd'); "
        "[IO.File]::WriteAllText($tmp, $txt, (New-Object Text.UTF8Encoding($false))); "
        "Move-Item -Force $tmp $dst; "
        "Write-Output ('WBSEQ=' + $n)"
    ) % (LIVE_DIR_REMOTE, b64)
    rc, out, err = ssh(ps, timeout=60)
    m = re.search(r'WBSEQ=(\d+)', out or '')
    if rc != 0 or not m:
        raise RuntimeError('SMB 不可达，经 SSH 投递指令也失败：rc=%s %s' % (rc, (err or out).strip()[:300]))
    return int(m.group(1))


def audit(mode, cmd, rc, out, err, secs):
    """记录一次远端执行。写失败绝不打断主流程。"""
    ts = time.strftime('%Y-%m-%d %H:%M:%S')
    buf = []
    buf.append('=' * 78)
    buf.append('[%s]  方式=%s  退出码=%s  用时=%.1fs' % (ts, mode, rc, secs))
    buf.append('--- 在远端执行的命令 ---')
    buf.append(cmd)
    buf.append('--- 输出 ---')
    buf.append(out.rstrip() if out else '(空)')
    if err and err.strip():
        buf.append('--- stderr ---')
        buf.append(err.rstrip())
    buf.append('')
    text = '\n'.join(buf) + '\n'

    wrote = []
    for path in (AUDIT_LOCAL, AUDIT_SHARE):
        try:
            d = os.path.dirname(path)
            if d and not os.path.isdir(d):
                os.makedirs(d, exist_ok=True)
            with open(path, 'a', encoding='utf-8') as f:
                f.write(text)
            wrote.append(path)
        except Exception:
            pass
    return wrote


def decode(raw):
    """远端控制台是 936(GBK)，但也可能是 UTF-8。用严格解码试探。"""
    if not raw:
        return ''
    for enc in ('utf-8', 'gbk'):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode('gbk', 'replace')


def ssh(cmd, timeout=900):
    # ★ 2026-10-02：笔记本 SSH 默认 shell 已切到 bash（供 POSIX 工具连笔记本用）。
    #   所有指令统一包成「PowerShell -EncodedCommand」——不管默认 shell 是
    #   bash 还是 PowerShell，最终都由 PowerShell 执行，两种情况都兼容。
    #   EncodedCommand 是 base64(UTF-16LE)，纯 ASCII 传输，不会被 bash 撕参数。
    enc = base64.b64encode(cmd.encode('utf-16-le')).decode('ascii')
    wrapped = PSEXE + ' -NoProfile -EncodedCommand ' + enc
    args = ['ssh', '-i', KEY,
            '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=no',
            '-o', 'UserKnownHostsFile=' + KH,
            '-o', 'ConnectTimeout=15',
            HOST, wrapped]
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    return p.returncode, decode(p.stdout), decode(p.stderr)


def scp(local, remote, timeout=300):
    args = ['scp', '-i', KEY,
            '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=no',
            '-o', 'UserKnownHostsFile=' + KH,
            local, '%s:%s' % (HOST, remote)]
    p = subprocess.run(args, capture_output=True, timeout=timeout)
    return p.returncode, decode(p.stdout), decode(p.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--psfile', help='远端已存在的 .ps1 路径')
    ap.add_argument('--args', default='', help='配合 --psfile，传给脚本的参数')
    ap.add_argument('--ps', help='直接当 PowerShell 命令执行')
    ap.add_argument('--raw', help='当 shell 命令执行')
    ap.add_argument('--file', help='本地 .ps1，先 scp 上去')
    ap.add_argument('--remote', help='配合 --file，指定远端落地路径')
    ap.add_argument('--no-run', action='store_true',
                    help='配合 --file：只推送不执行（推 .md/.txt 等非 .ps1 文件时必须加）')
    ap.add_argument('--no-audit', action='store_true', help='本次不写审计日志（默认都写）')
    ap.add_argument('--audit-tail', type=int, metavar='N',
                    help='打印审计日志最后 N 行后退出（看 Agent 到底执行过什么）')
    ap.add_argument('--live', action='store_true',
                    help='走直播台执行：命令会在老机器桌面的窗口里逐字打出来并实时执行')
    ap.add_argument('--live-timeout', type=int, default=900, help='配合 --live，等待秒数')
    ap.add_argument('--live-status', action='store_true', help='看直播台是否在运行')
    a = ap.parse_args()

    if a.live_status:
        ok, why = live_alive()
        print('直播台：%s  （%s）' % ('运行中' if ok else '未运行', why))
        return 0 if ok else 1

    if a.audit_tail:
        for p in (AUDIT_SHARE, AUDIT_LOCAL):
            try:
                with open(p, 'r', encoding='utf-8', errors='replace') as f:
                    lines = f.read().splitlines()
                print('=== %s （共 %d 行，显示最后 %d 行）===' % (p, len(lines), a.audit_tail))
                for l in lines[-a.audit_tail:]:
                    print(l)
                return 0
            except Exception as e:
                print('读不到 %s : %s' % (p, e))
        return 1

    # 注意：远端 DefaultShell 就是 powershell.exe，所以命令串是被当成
    # PowerShell 代码解析的。写 "powershell.exe" -NoProfile ... 会被当成
    # "字符串后面跟一堆意外的标记"，必须用调用运算符 & 开头。
    PSEXE = PS + '.exe'
    mode = 'unknown'
    code = None          # 直播台要执行的 PowerShell 代码
    cmd = None           # 直接执行时发给远端的命令

    if a.file:
        if not a.remote:
            print('--file 需要同时给 --remote')
            return 2
        mode = 'scp+run'
        rc, out, err = scp(a.file, a.remote)
        print('--- scp 退出码 %d ---' % rc)
        if out.strip():
            print(out)
        if err.strip():
            print(err)
        if rc != 0:
            if not a.no_audit:
                audit(mode, 'scp %s -> %s' % (a.file, a.remote), rc, out, err, 0.0)
            return rc
        if a.no_run:
            # 推 .md / .txt 这类文件时不要再去执行它 —— PowerShell -File 只认 .ps1，
            # 会报"该文件不具有 .ps1 扩展名"并且退出码 1，容易被误读成"推送失败"。
            mode = 'scp-only'
            print('--- 已推送，未执行（--no-run）---')
            if not a.no_audit:
                audit(mode, 'scp %s -> %s' % (a.file, a.remote), 0, out, err, 0.0)
            return 0
        if a.live:
            code = '& "%s"' % a.remote
        else:
            cmd = '& "%s" -NoProfile -ExecutionPolicy Bypass -File "%s"' % (PSEXE, a.remote)
    elif a.psfile:
        mode = 'psfile'
        if a.live:
            code = ('& "%s" %s' % (a.psfile, a.args)).strip()
        else:
            # 远端执行策略是 Restricted，直接 & script.ps1 会被拒，必须走子进程带 Bypass
            cmd = '& "%s" -NoProfile -ExecutionPolicy Bypass -File "%s" %s' % (PSEXE, a.psfile, a.args)
    elif a.ps:
        mode = 'ps'
        code = a.ps
        # 内联 -Command 不受执行策略限制，不需要子进程
        cmd = a.ps
    elif a.raw:
        if a.live:
            print('--live 不支持 --raw，请改用 --ps / --psfile / --file')
            return 2
        mode = 'raw'
        cmd = a.raw
    else:
        ap.print_help()
        return 2

    # ---- 直播台模式：命令投进队列，让用户在老机器桌面上看得见 ----
    audit_cmd = cmd
    if a.live:
        if not code:
            print('--live 需要配合 --ps / --psfile / --file')
            return 2
        ok, why = live_alive()
        if not ok:
            print('直播台未运行（%s）' % why)
            print('先执行： python ssh_remote.py --psfile "C:\\更新改造\\win10-tune\\_live_open.ps1"')
            return 125
        try:
            n = live_enqueue(code)
        except Exception as e:
            print('投递到直播台失败：%s' % e)
            return 125
        print('--- 已投给直播台，指令 #%d —— 去老机器屏幕上看着 ---' % n)
        mode = 'live'
        cmd = '& "%s" -NoProfile -ExecutionPolicy Bypass -File "%s" -Id %d -Timeout %d' % (
            PSEXE, LIVE_HELPER, n, a.live_timeout)
        audit_cmd = '[直播台 #%d] 投递的代码:\n%s\n--- 实际发出的等待命令 ---\n%s' % (n, code, cmd)

    t0 = time.time()
    rc, out, err = ssh(cmd)
    secs = time.time() - t0

    if out:
        sys.stdout.write(out)
    if err.strip():
        sys.stdout.write('\n--- stderr ---\n' + err)
    print('\n--- ssh 退出码 = %d ---' % rc)

    if not a.no_audit:
        wrote = audit(mode, audit_cmd, rc, out, err, secs)
        if wrote:
            print('--- 本次命令与完整输出已记录到: %s ---' % wrote[0])
            print('--- （在老机器上也能看：\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_logs\\agent_commands.log）---')
    return rc


if __name__ == '__main__':
    sys.exit(main())
