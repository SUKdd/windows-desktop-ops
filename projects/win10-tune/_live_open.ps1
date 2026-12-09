# =====================================================================
#  在【用户交互会话(会话1)】里把直播台窗口弹出来
#  从 SSH 会话（会话0）直接起的进程没有窗口，必须借计划任务 +
#  LogonType=Interactive 才能落到桌面上。
#
#  用法：
#    打开直播台   & _live_open.ps1
#    关闭并清理   & _live_open.ps1 -Close
# =====================================================================
[CmdletBinding()]
param([switch]$Close)

$ErrorActionPreference = 'Continue'
$Root     = $PSScriptRoot
$TaskName = 'WB_LiveMirror'
$Bat      = Join-Path $Root 'Run_直播窗口.bat'
$Live     = Join-Path $Root '_live'
$Heart    = Join-Path $Live 'heartbeat.txt'
$StopF    = Join-Path $Live 'STOP'
$Me       = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
$Machine  = [System.Environment]::MachineName

function MirrorProcs {
    @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
      Where-Object { $_.CommandLine -like '*Live_Mirror.ps1*' })
}

if ($Close) {
    Write-Host '--- 关闭直播台 ---'
    try { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue } catch {}
    try { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue } catch {}
    New-Item -ItemType File -Path $StopF -Force | Out-Null
    Start-Sleep -Seconds 1
    $ps = MirrorProcs
    foreach ($p in $ps) { try { Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop } catch {} }
    Remove-Item $StopF -Force -ErrorAction SilentlyContinue
    Write-Host ("  已停止 {0} 个窗口进程，计划任务已删除。" -f $ps.Count) -ForegroundColor Green
    return
}

# ---- 已经在跑就不用重复开 ----
if (Test-Path $Heart) {
    $age = ((Get-Date) - (Get-Item $Heart).LastWriteTime).TotalSeconds
    if ($age -lt 10) {
        Write-Host ("  直播台已在运行（心跳 {0:N0} 秒前）" -f $age) -ForegroundColor Green
        foreach ($p in (MirrorProcs)) { Write-Host ("    进程 PID {0}  会话 {1}" -f $p.ProcessId, (Get-Process -Id $p.ProcessId).SessionId) -ForegroundColor DarkGray }
        return
    }
}

# ---- 交互会话存在吗（没人登录就没法显示窗口）----
$interactive = $false
try {
    $q = & query.exe session 2>&1 | Out-String
    if ($q -match 'console\s+\S+\s+1\s+\S*运行|console\s+\S+\s+1\s+Active') { $interactive = $true }
    if (-not $interactive -and $q -match '\s1\s+') { $interactive = $true }
} catch {}
if (-not $interactive) {
    Write-Host '  警告：没检测到活动的交互会话（可能没人登录 / 屏幕锁着），窗口可能看不见。' -ForegroundColor Yellow
}

# ---- 注册 + 启动 ----
if (-not (Test-Path $Bat)) { Write-Host ("  找不到启动器: {0}" -f $Bat) -ForegroundColor Red; return }

$act  = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument ('/c "' + $Bat + '"')
$prin = New-ScheduledTaskPrincipal -UserId ("{0}\{1}" -f $Machine, $Me.Split('\')[-1]) -LogonType Interactive -RunLevel Highest
$set  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                                     -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew `
                                     -StartWhenAvailable
Register-ScheduledTask -TaskName $TaskName -Action $act -Principal $prin -Settings $set -Force | Out-Null
Start-ScheduledTask -TaskName $TaskName
Write-Host '  已下发启动任务，等待窗口就绪...' -ForegroundColor Cyan

$ok = $false
for ($i = 0; $i -lt 24; $i++) {
    Start-Sleep -Milliseconds 500
    if (Test-Path $Heart) {
        $age = ((Get-Date) - (Get-Item $Heart).LastWriteTime).TotalSeconds
        if ($age -lt 10) { $ok = $true; break }
    }
}

if ($ok) {
    Write-Host '  直播台已启动。' -ForegroundColor Green
    foreach ($p in (MirrorProcs)) {
        $sess = (Get-Process -Id $p.ProcessId -ErrorAction SilentlyContinue).SessionId
        Write-Host ("    进程 PID {0}  会话 {1}   {2}" -f $p.ProcessId, $sess, $(if ($sess -eq 1) { '（在桌面上，可见）' } else { '（不在会话1，可能看不见）' })) `
            -ForegroundColor $(if ($sess -eq 1) { 'Green' } else { 'Yellow' })
    }
} else {
    Write-Host '  没等到心跳。检查一下：' -ForegroundColor Red
    Write-Host ("    计划任务状态: {0}" -f (Get-ScheduledTask -TaskName $TaskName).State) -ForegroundColor DarkGray
    $ir = (Get-ScheduledTask -TaskName $TaskName | Get-ScheduledTaskInfo)
    Write-Host ("    上次结果码  : {0}" -f $ir.LastTaskResult) -ForegroundColor DarkGray
    Write-Host '    也可以让用户直接双击 Run_直播窗口.bat' -ForegroundColor Yellow
}
