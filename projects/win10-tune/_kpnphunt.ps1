# =====================================================================
#  _kpnphunt.ps1 —— 读 Kernel-PnP / Driver Watchdog / DSM 三个日志
#  以及用事件 100 里的精确 BootStartTime 重新圈启动窗口，把窗口内
#  所有日志的事件都捞出来。
#  全程只读。
# =====================================================================
[CmdletBinding()]
param([string]$Report = 'C:\更新改造\win10-tune\_reports\kpnphunt.txt')

$ErrorActionPreference = 'Continue'
Remove-Item Alias:H -Force -ErrorAction SilentlyContinue

$lines = New-Object System.Collections.Generic.List[string]
function Emit([string]$s = '') { $lines.Add($s); Write-Output $s }
function Head([string]$t) {
    Emit ''
    Emit ('=' * 78)
    Emit ('  ' + $t)
    Emit ('=' * 78)
}
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

Emit ('# _kpnphunt.ps1   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

function Get-EvSafe {
    param([string]$Log, [int]$Max = 500, [hashtable]$Filter)
    if ($Filter) {
        try { return @(Get-WinEvent -FilterHashtable $Filter -ErrorAction Stop) } catch {}
    }
    try { return @(Get-WinEvent -LogName $Log -MaxEvents $Max -ErrorAction Stop) } catch {}
    try { return @(Get-WinEvent -LogName $Log -Oldest -MaxEvents 5000 -ErrorAction Stop) } catch {}
    return @()
}

# ---------------------------------------------------------------------
Head 'A. 事件 100 历史（全部）—— 找 78.5 秒是从哪天开始的'
$boots = @()
try {
    $boots = Get-EvSafe -Log 'Microsoft-Windows-Diagnostics-Performance/Operational' -Filter @{
        LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100
    }
    Emit ("  共 {0} 条事件 100" -f $boots.Count)
    Sub 'BootStartTime | BootTime | SmssInit | S0 | S1 | DriverInit | Explorer | PostBoot | 降级 | 已定位'
    foreach ($e in ($boots | Sort-Object TimeCreated -Descending)) {
        $d = @{}
        try {
            $xml = [xml]$e.ToXml()
            foreach ($n in $xml.Event.EventData.Data) { $d[[string]$n.Name] = [string]$n.'#text' }
        } catch {}
        $st = ''
        try {
            $st = ([datetime]$d['BootStartTime']).ToLocalTime().ToString('yyyy-MM-dd HH:mm:ss')
        } catch { $st = $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') }
        Emit ("  {0} | {1,8} | {2,7} | {3,6} | {4,7} | {5,7} | {6,7} | {7,7} | {8,-6} | {9}" -f `
              $st, $d['BootTime'], $d['BootSmssInitTime'], $d['Session0InitDuration'],
              $d['Session1InitDuration'], $d['BootDriverInitTime'], $d['BootExplorerInitTime'],
              $d['BootPostBootTime'], $d['BootIsDegradation'], $d['BootIsRootCauseIdentified'])
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head 'B. Microsoft-Windows-Kernel-PnP/Configuration（全部）'
try {
    $ev = Get-EvSafe -Log 'Microsoft-Windows-Kernel-PnP/Configuration'
    Emit ("  共 {0} 条" -f $ev.Count)
    $byId = $ev | Group-Object Id | Sort-Object Count -Descending
    Sub '按事件 ID 统计'
    foreach ($g in $byId) { Emit ("  id={0,-6} x{1}" -f $g.Name, $g.Count) }

    Sub '全部事件（按时间正序）'
    foreach ($e in ($ev | Sort-Object TimeCreated)) {
        $msg = ($e.Message -replace '\s+', ' ')
        if ($msg.Length -gt 170) { $msg = $msg.Substring(0, 170) + '...' }
        Emit ("  {0}  id={1,-5} L={2,-3} {3}" -f $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'), $e.Id, $e.Level, $msg)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head 'C. Microsoft-Windows-Kernel-PnP/Driver Watchdog（全部）—— 谁加载超时'
try {
    $ev = Get-EvSafe -Log 'Microsoft-Windows-Kernel-PnP/Driver Watchdog'
    Emit ("  共 {0} 条" -f $ev.Count)
    foreach ($e in ($ev | Sort-Object TimeCreated)) {
        $msg = ($e.Message -replace '\s+', ' ')
        if ($msg.Length -gt 200) { $msg = $msg.Substring(0, 200) + '...' }
        Emit ("  {0}  id={1,-5} L={2,-3} {3}" -f $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'), $e.Id, $e.Level, $msg)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head 'D. Microsoft-Windows-DeviceSetupManager/Admin（最近 80 条）'
try {
    $ev = Get-EvSafe -Log 'Microsoft-Windows-DeviceSetupManager/Admin' -Max 80
    Emit ("  共 {0} 条" -f $ev.Count)
    foreach ($e in ($ev | Sort-Object TimeCreated -Descending | Select-Object -First 80)) {
        $msg = ($e.Message -replace '\s+', ' ')
        if ($msg.Length -gt 160) { $msg = $msg.Substring(0, 160) + '...' }
        Emit ("  {0}  id={1,-5} {2}" -f $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'), $e.Id, $msg)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head 'E. 用精确 BootStartTime 重新圈窗口，捞启动窗口内的所有事件'
$winStart = $null; $winEnd = $null
if ($boots.Count -gt 0) {
    $latest = $boots | Sort-Object TimeCreated -Descending | Select-Object -First 1
    try {
        $xml = [xml]$latest.ToXml()
        foreach ($n in $xml.Event.EventData.Data) {
            if ($n.Name -eq 'BootStartTime') { $winStart = ([datetime]$n.'#text').ToLocalTime() }
            if ($n.Name -eq 'BootEndTime')   { $winEnd   = ([datetime]$n.'#text').ToLocalTime() }
        }
    } catch {}
}
if (-not $winStart) { $winStart = (Get-Date).AddHours(-2) }
if (-not $winEnd)   { $winEnd = $winStart.AddSeconds(200) }

Emit ("  窗口（本地时间）: {0} ~ {1}" -f $winStart.ToString('yyyy-MM-dd HH:mm:ss'),
                                          $winEnd.ToString('yyyy-MM-dd HH:mm:ss'))

$allLogs = @()
try {
    $allLogs = @(Get-WinEvent -ListLog * -ErrorAction SilentlyContinue |
                 Where-Object { $_.IsEnabled -and $_.RecordCount -gt 0 })
} catch {}
Emit ("  已启用且有记录的日志: {0} 个，逐个查..." -f $allLogs.Count)

$hits = @()
$n = 0
foreach ($lg in $allLogs) {
    $n++
    if ($n % 40 -eq 0) { Emit ("      ... {0}/{1}" -f $n, $allLogs.Count) }
    try {
        $r = @(Get-WinEvent -FilterHashtable @{
                    LogName = $lg.LogName; StartTime = $winStart; EndTime = $winEnd
              } -ErrorAction Stop)
        foreach ($e in $r) { $hits += $e }
    } catch {}
}
Emit ("  窗口内事件共 {0} 条" -f $hits.Count)

Sub '按来源统计'
foreach ($g in ($hits | Group-Object ProviderName | Sort-Object Count -Descending)) {
    Emit ("  {0,-52} x{1}" -f $g.Name, $g.Count)
}

Sub '时间线（★ = 与上一条间隔 >= 2 秒）'
$prev = $null
foreach ($e in ($hits | Sort-Object TimeCreated)) {
    $gap = ''
    $star = ' '
    if ($prev) {
        $dt = ($e.TimeCreated - $prev).TotalSeconds
        if ($dt -ge 2) { $gap = ('+{0:N1}s' -f $dt); $star = '★' }
        else { $gap = ('+{0:N2}s' -f $dt) }
    }
    $rel = ($e.TimeCreated - $winStart).TotalSeconds
    $msg = ($e.Message -replace '\s+', ' ')
    if ($msg.Length -gt 110) { $msg = $msg.Substring(0, 110) + '...' }
    Emit ("  {0}{1}  +{2,6:N1}s  id={3,-6} {4,-44} {5}" -f `
          $star, $e.TimeCreated.ToString('HH:mm:ss'), $rel, $e.Id, $e.ProviderName, $msg)
    $prev = $e.TimeCreated
}

# ---------------------------------------------------------------------
try {
    $dir = Split-Path $Report -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $lines -join "`r`n" | Set-Content -Path $Report -Encoding UTF8
    Emit ''
    Emit ('# 完整输出已写入: ' + $Report)
} catch { Write-Output ('写报告失败: ' + $_.Exception.Message) }
