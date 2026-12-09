# =====================================================================
#  WorkBuddy · 远程操作实时直播台
#
#  在老机器桌面上开一个窗口，把 Agent 发来的命令逐字打出来、
#  当场执行、输出实时滚动。不是日志，是直播。
#
#  通信方式：Agent 往 _live\inbox\<n>.cmd 写命令，
#            本窗口执行后把输出写进 _live\out\<n>.out，
#            并落 _live\out\<n>.done（内容=退出码）。
#  心跳：_live\heartbeat.txt（Agent 靠它判断直播台是否在跑）
#  停止：建一个 _live\STOP 文件即可
# =====================================================================
$ErrorActionPreference = 'Continue'

$Root  = $PSScriptRoot
$Live  = Join-Path $Root '_live'
$Inbox = Join-Path $Live 'inbox'
$Run   = Join-Path $Live 'run'
$Out   = Join-Path $Live 'out'
$Heart = Join-Path $Live 'heartbeat.txt'
$StopF = Join-Path $Live 'STOP'

foreach ($d in @($Live, $Inbox, $Run, $Out)) {
    if (-not (Test-Path $d)) { New-Item -ItemType Directory -Path $d -Force | Out-Null }
}
Remove-Item $StopF -Force -ErrorAction SilentlyContinue
# 清掉上次残留的队列（避免重启后重复执行旧命令）
Get-ChildItem $Inbox -Filter '*.cmd' -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue

try { $Host.UI.RawUI.WindowTitle = 'WorkBuddy 远程操作 · 实时直播台' } catch {}
try {
    $raw = $Host.UI.RawUI
    $raw.BufferSize = New-Object System.Management.Automation.Host.Size(120, 4000)
    $raw.WindowSize = New-Object System.Management.Automation.Host.Size(110, 38)
    $raw.BackgroundColor = 'Black'; $raw.ForegroundColor = 'Gray'
    Clear-Host
} catch {}

$PSEXE = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$script:count = 0

function Bar([string]$t, [string]$c = 'Cyan') {
    $line = '═' * 74
    Write-Host $line -ForegroundColor $c
    Write-Host ("  " + $t) -ForegroundColor $c
    Write-Host $line -ForegroundColor $c
}

# ------------------------------------------------------------------ 开场
Bar 'WorkBuddy  ·  远程操作实时直播台'
Write-Host ("   主机  : {0}" -f $env:COMPUTERNAME) -ForegroundColor DarkGray
Write-Host ("   通道  : SSH 密钥登录（Agent 从另一台机器接入）") -ForegroundColor DarkGray
Write-Host ("   模式  : 命令逐条下发 → 本窗口当场执行 → 输出实时滚动") -ForegroundColor DarkGray
Write-Host ("   队列  : {0}" -f $Inbox) -ForegroundColor DarkGray
Write-Host ("   停止  : 在本目录建一个名为 STOP 的空文件") -ForegroundColor DarkGray
Write-Host ''
Write-Host ("   {0} 已就绪，等待 Agent 下发指令 ..." -f (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Green
Write-Host ''

$spin = @('|', '/', '-', '\')
$si = 0

# ------------------------------------------------------------------ 主循环
while (-not (Test-Path $StopF)) {
    $si++
    try { [System.IO.File]::WriteAllText($Heart, (Get-Date).ToString('s')) } catch {}

    $jobs = @(Get-ChildItem $Inbox -Filter '*.cmd' -ErrorAction SilentlyContinue |
              Sort-Object { [int]($_.BaseName) })

    if ($jobs.Count -eq 0) {
        # 空转时把光标那行刷新成心跳，看起来是"活着"的
        Write-Host ("`r   {0} 监听中 ... 已执行 {1} 条   {2}" -f $spin[$si % 4], $script:count, (Get-Date -Format 'HH:mm:ss')) -NoNewline -ForegroundColor DarkGray
        Start-Sleep -Milliseconds 400
        continue
    }
    Write-Host ("`r" + (' ' * 78) + "`r") -NoNewline

    foreach ($j in $jobs) {
        $id   = $j.BaseName
        $code = ''
        try { $code = [System.IO.File]::ReadAllText($j.FullName, [System.Text.Encoding]::UTF8) } catch {}
        Remove-Item $j.FullName -Force -ErrorAction SilentlyContinue
        if (-not $code.Trim()) { continue }

        $script:count++
        $outF = Join-Path $Out "$id.out"
        $doneF = Join-Path $Out "$id.done"
        Remove-Item $outF, $doneF -Force -ErrorAction SilentlyContinue

        Write-Host ''
        Write-Host ('─' * 74) -ForegroundColor DarkCyan
        Write-Host ("  ★ 指令 #{0}   下发于 {1}" -f $id, (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Cyan
        Write-Host ('─' * 74) -ForegroundColor DarkCyan

        # 逐字打出来
        Write-Host '  PS> ' -NoNewline -ForegroundColor DarkGreen
        foreach ($ch in $code.Trim().ToCharArray()) {
            Write-Host $ch -NoNewline -ForegroundColor Green
            Start-Sleep -Milliseconds 6
        }
        Write-Host ''
        Write-Host ''

        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $ps1 = Join-Path $Run "$id.ps1"
        try {
            [System.IO.File]::WriteAllText($ps1, $code, (New-Object System.Text.UTF8Encoding($true)))
        } catch {}

        # 执行并把输出边产生边打印、边落盘
        $ok = $true
        try {
            & $ps1 *>&1 | ForEach-Object {
                $line = if ($null -eq $_) { '' } else { $_.ToString() }
                Write-Host ("  " + $line)
                try { [System.IO.File]::AppendAllText($outF, $line + "`r`n", (New-Object System.Text.UTF8Encoding($false))) } catch {}
            }
        } catch {
            $ok = $false
            $msg = '  [异常] ' + $_.Exception.Message
            Write-Host $msg -ForegroundColor Red
            try { [System.IO.File]::AppendAllText($outF, $msg + "`r`n", (New-Object System.Text.UTF8Encoding($false))) } catch {}
        }
        $sw.Stop()

        $rc = 0
        if (-not $ok) { $rc = 1 }
        elseif ($LASTEXITCODE -ne $null) { $rc = $LASTEXITCODE }

        try { [System.IO.File]::WriteAllText($doneF, "$rc", (New-Object System.Text.UTF8Encoding($false))) } catch {}

        Write-Host ''
        if ($rc -eq 0) {
            Write-Host ("  √ 完成   退出码=0   用时 {0:N1} 秒" -f $sw.Elapsed.TotalSeconds) -ForegroundColor Green
        } else {
            Write-Host ("  × 结束   退出码={0}   用时 {1:N1} 秒" -f $rc, $sw.Elapsed.TotalSeconds) -ForegroundColor Yellow
        }
    }
}

Write-Host ''
Bar '直播台已停止' 'Yellow'
Write-Host ("  共执行 {0} 条指令，结束于 {1}" -f $script:count, (Get-Date -Format 'HH:mm:ss')) -ForegroundColor Yellow
Write-Host ''
