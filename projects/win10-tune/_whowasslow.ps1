# =====================================================================
#  Windows 自己的"慢在哪"报告 —— 把字段全打出来
#  Diagnostics-Performance 在开机结束时会写 101/102/103/104/106/108/109/110，
#  每条都点名"哪个组件 + 花了多久 + 退化了多少"。
#  上一轮我只打印了名字，这次把所有字段都摊开。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 76); Write-Host "  $t"; Write-Host ('=' * 76) }

$log = 'Microsoft-Windows-Diagnostics-Performance/Operational'
$ev = @(Get-WinEvent -LogName $log -MaxEvents 400 -ErrorAction SilentlyContinue)

Head '1. 日志里出现过的所有事件 ID 及次数'
$ev | Group-Object Id | Sort-Object { [int]$_.Name } | ForEach-Object {
    Write-Host ("  ID {0,-5} {1,4} 条" -f $_.Name, $_.Count)
}

Head '2. 本次开机结束时写下的全部报告（12:05:41 ~ 12:05:43），字段全展开'
$last = @($ev | Where-Object { $_.TimeCreated -ge (Get-Date '2026-09-13 12:05:38') -and $_.TimeCreated -le (Get-Date '2026-09-13 12:05:45') } |
         Sort-Object TimeCreated)
if (-not $last.Count) {
    # 兜底：按最近一次事件 100 的时间取
    $b = ($ev | Where-Object { $_.Id -eq 100 } | Select-Object -First 1)
    if ($b) { $last = @($ev | Where-Object { [Math]::Abs(($_.TimeCreated - $b.TimeCreated).TotalSeconds) -lt 5 } | Sort-Object TimeCreated) }
}
Write-Host ("  共 {0} 条" -f $last.Count)
foreach ($e in $last) {
    Write-Host ''
    Write-Host ("  === [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('HH:mm:ss.fff'), $e.LevelDisplayName) -ForegroundColor Cyan
    $x = [xml]$e.ToXml()
    foreach ($n in $x.Event.EventData.Data) {
        $v = $n.'#text'
        if ($v -is [string] -and $v.Length -gt 120) { $v = $v.Substring(0, 120) + '...' }
        Write-Host ("      {0,-34} = {1}" -f $n.Name, $v)
    }
    if (-not $x.Event.EventData.Data) {
        $m = ($e.Message -replace "`r`n", ' | ')
        Write-Host ("      (无结构化字段) {0}" -f $m)
    }
}

Head '3. 历次开机里被点名"慢"的组件（101 启动应用慢 / 102 驱动慢 / 103 服务慢 / 104 组件慢 / 108 / 109 设备慢 / 110 会话慢）'
$named = @($ev | Where-Object { $_.Id -in 101,102,103,104,106,107,108,109,110 } | Sort-Object TimeCreated -Descending | Select-Object -First 40)
Write-Host ("  共 {0} 条" -f $named.Count)
Write-Host ''
Write-Host ('  {0,-18}{1,-6}{2,-34}{3,12}{4,12}' -f '时间', 'ID', '被点名的组件', '耗时(ms)', '退化(ms)')
Write-Host ('  ' + ('-' * 88))
foreach ($e in $named) {
    $x = [xml]$e.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    $name = ''
    foreach ($k in @('Name','FriendlyName','FileName','ServiceName','DeviceName','ApplicationName','Component')) {
        if ($d.ContainsKey($k) -and $d[$k]) { $name = $d[$k]; break }
    }
    $tot = ''; $deg = ''
    foreach ($k in @('TotalTime','Duration','TotalTimeMs')) { if ($d.ContainsKey($k)) { $tot = $d[$k]; break } }
    foreach ($k in @('DegradationTime','Degradation')) { if ($d.ContainsKey($k)) { $deg = $d[$k]; break } }
    if ($name.Length -gt 32) { $name = $name.Substring(0, 32) }
    Write-Host ('  {0,-18}{1,-6}{2,-34}{3,12}{4,12}' -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $e.Id, $name, $tot, $deg)
}

Head '4. Kernel-ShimEngine（应用兼容性垫片 —— 坏垫片会让进程启动极慢）'
foreach ($lg in @('Microsoft-Windows-Kernel-ShimEngine/Operational', 'Microsoft-Windows-Kernel-ShimEngine/Debug')) {
    $c = @(Get-WinEvent -LogName $lg -MaxEvents 40 -ErrorAction SilentlyContinue)
    Write-Host ("  {0} : {1} 条" -f $lg, $c.Count)
    foreach ($e in ($c | Sort-Object TimeCreated -Descending | Select-Object -First 8)) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 100) { $m = $m.Substring(0, 100) }
        Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
}

Head '5. 是否有挂起的更新 / 待重启（会在开机时做服务操作，造成固定等待）'
$chk = [ordered]@{
    'CBS\RebootPending'        = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending'
    'CBS\PackagesPending'      = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\PackagesPending'
    'WU\RebootRequired'        = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'
    'WU\PostRebootReporting'   = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\PostRebootReporting'
    'PendingFileRenameOperations' = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
}
foreach ($k in $chk.Keys) {
    if ($k -eq 'PendingFileRenameOperations') {
        $v = (Get-ItemProperty $chk[$k] -Name PendingFileRenameOperations -ErrorAction SilentlyContinue).PendingFileRenameOperations
        Write-Host ("  {0,-30} = {1} 条" -f $k, @($v).Count)
        foreach ($l in @($v)) { if ($l) { Write-Host ("      {0}" -f $l) } }
    } else {
        Write-Host ("  {0,-30} = {1}" -f $k, (Test-Path $chk[$k]))
    }
}
Write-Host ''
Write-Host '  TrustedInstaller / 更新相关服务当前状态:'
foreach ($s in @('TrustedInstaller','wuauserv','UsoSvc','DoSvc','BITS')) {
    $sv = Get-Service -Name $s -ErrorAction SilentlyContinue
    if ($sv) { Write-Host ("    {0,-18} {1,-10} {2}" -f $s, $sv.Status, $sv.StartType) }
}

Write-Host ''
Write-Host '----- WHOWASSLOW-DONE -----'
