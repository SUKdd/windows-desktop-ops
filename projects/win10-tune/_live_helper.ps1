# =====================================================================
#  配合 Live_Mirror.ps1：等某条指令执行完，并把输出流式回传
#  Agent 侧调用： & powershell -NoProfile -ExecutionPolicy Bypass -File _live_helper.ps1 -Id 3
#  退出码 = 那条指令的退出码（124 = 等超时，125 = 直播台没在跑）
# =====================================================================
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Id,
    [int]$Timeout = 900
)

$ErrorActionPreference = 'Continue'
$Root   = $PSScriptRoot
$Out    = Join-Path $Root '_live\out'
$Heart  = Join-Path $Root '_live\heartbeat.txt'
$outF   = Join-Path $Out "$Id.out"
$doneF  = Join-Path $Out "$Id.done"

# 直播台没在跑就直接说清楚，别傻等
$alive = $false
if (Test-Path $Heart) {
    if (((Get-Date) - (Get-Item $Heart).LastWriteTime).TotalSeconds -lt 10) { $alive = $true }
}
if (-not $alive) {
    Write-Output '[直播台未运行] 请先执行 _live_open.ps1，或在老机器上双击 Run_直播窗口.bat'
    exit 125
}

$printed = 0
$sw = [System.Diagnostics.Stopwatch]::StartNew()

function Flush-New {
    param([ref]$n)
    if (-not (Test-Path $outF)) { return }
    $all = @(Get-Content $outF -Encoding UTF8 -ErrorAction SilentlyContinue)
    if ($all.Count -gt $n.Value) {
        for ($i = $n.Value; $i -lt $all.Count; $i++) { Write-Output $all[$i] }
        $n.Value = $all.Count
    }
}

while ($true) {
    Flush-New -n ([ref]$printed)
    if (Test-Path $doneF) {
        Start-Sleep -Milliseconds 200
        Flush-New -n ([ref]$printed)
        $rc = 0
        try { $rc = [int]((Get-Content $doneF -Raw -Encoding UTF8).Trim()) } catch {}
        exit $rc
    }
    if ($sw.Elapsed.TotalSeconds -gt $Timeout) {
        Write-Output ("[直播台等待超时 {0} 秒]" -f $Timeout)
        exit 124
    }
    Start-Sleep -Milliseconds 250
}
