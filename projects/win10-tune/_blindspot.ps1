# =====================================================================
#  挖出开机盲区（事件日志服务启动前的那 115 秒）里到底发生了什么
#
#  已知：本次开机 BootStartTime = 12:02:01，事件日志服务 12:03:04(+123s) 才启动，
#        所以 +7s ~ +122s 这段时间在 System/Application 里完全空白。
#        但 ETW 类日志（Kernel-PnP / CodeIntegrity / Kernel-Boot 等）是直接落盘的，
#        它们能记下那段盲区。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 74); Write-Host "  $t"; Write-Host ('=' * 74) }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$wa   = $boot.AddSeconds(4)
$wb   = $boot.AddSeconds(124)
Write-Host ("  开机时刻 : {0}" -f $boot)
Write-Host ("  盲区窗口 : +4s ~ +124s")

# ---------------------------------------------------------------- 1
Head '1. 全量枚举：哪些日志在盲区里真的有记录'
$logs = @(Get-WinEvent -ListLog * -ErrorAction SilentlyContinue |
          Where-Object { $_.IsEnabled -and $_.RecordCount -gt 0 } | Sort-Object LogName)
Write-Host ("  已启用且有记录的日志共 {0} 个，逐个查盲区窗口..." -f $logs.Count)
Write-Host ''

$hit = @()
$n = 0
foreach ($lg in $logs) {
    $n++
    if ($n % 25 -eq 0) { Write-Host ("    ... 已查 {0}/{1}" -f $n, $logs.Count) }
    $e = @(Get-WinEvent -FilterHashtable @{ LogName = $lg.LogName; StartTime = $wa; EndTime = $wb } -MaxEvents 200 -ErrorAction SilentlyContinue)
    if ($e.Count -gt 0) {
        $hit += [PSCustomObject]@{ Log = $lg.LogName; Count = $e.Count; Events = $e }
    }
}
Write-Host ''
Write-Host ("  盲区里有记录的日志：{0} 个" -f $hit.Count)
foreach ($h in ($hit | Sort-Object Count -Descending)) {
    Write-Host ("    {0,-62} {1,5} 条" -f $h.Log, $h.Count)
}

# ---------------------------------------------------------------- 2
Head '2. 盲区时间线（把所有命中日志的事件按时间合并）'
$flat = @()
foreach ($h in $hit) { $flat += $h.Events }
Write-Host ("  共 {0} 条" -f $flat.Count)
Write-Host ''
Write-Host ('  {0,-9}{1,-8}{2,-7}{3,-30}{4}' -f '距开机', '间隔', 'ID', '来源', '摘要')
Write-Host ('  ' + ('-' * 128))

$prev = $null
foreach ($e in ($flat | Sort-Object TimeCreated)) {
    $gap = ''; $star = ' '
    if ($prev) {
        $g = ($e.TimeCreated - $prev).TotalSeconds
        if ($g -ge 3) { $star = '★'; $gap = ('+{0:N1}s' -f $g) }
    }
    $prev = $e.TimeCreated
    $off = ($e.TimeCreated - $boot).TotalSeconds
    $src = ($e.ProviderName -replace 'Microsoft-Windows-', '')
    if ($src.Length -gt 28) { $src = $src.Substring(0, 28) }
    $m = ($e.Message -replace "`r`n", ' ')
    if ($m.Length -gt 58) { $m = $m.Substring(0, 58) }
    Write-Host ('  {0}{1,-9}{2,-8}{3,-7}{4,-30}{5}' -f $star, ('+{0:N0}s' -f $off), $gap, $e.Id, $src, $m)
}

# ---------------------------------------------------------------- 3
Head '3. 驱动/设备加载时间线（Kernel-PnP/Configuration）'
$pnp = @(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Configuration'; StartTime = $wa; EndTime = $wb } -MaxEvents 400 -ErrorAction SilentlyContinue)
Write-Host ("  盲区内 Kernel-PnP 事件 {0} 条" -f $pnp.Count)
if ($pnp.Count) {
    Write-Host ''
    Write-Host ('  {0,-9}{1,-7}{2}' -f '距开机', 'ID', '摘要')
    Write-Host ('  ' + ('-' * 110))
    foreach ($e in ($pnp | Sort-Object TimeCreated)) {
        $off = ($e.TimeCreated - $boot).TotalSeconds
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 92) { $m = $m.Substring(0, 92) }
        Write-Host ('  {0,-9}{1,-7}{2}' -f ('+{0:N1}s' -f $off), $e.Id, $m)
    }
}

# ---------------------------------------------------------------- 4
Head '4. 代码完整性 / 内存完整性（HVCI 会让老机器开机极慢）'
foreach ($lg in @('Microsoft-Windows-CodeIntegrity/Operational', 'Microsoft-Windows-CodeIntegrity/Verbose')) {
    $c = @(Get-WinEvent -FilterHashtable @{ LogName = $lg; StartTime = $wa; EndTime = $wb } -MaxEvents 60 -ErrorAction SilentlyContinue)
    Write-Host ("  {0} : {1} 条" -f $lg, $c.Count)
    foreach ($e in ($c | Sort-Object TimeCreated | Select-Object -First 12)) {
        $off = ($e.TimeCreated - $boot).TotalSeconds
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 88) { $m = $m.Substring(0, 88) }
        Write-Host ('    +{0,-6:N1}s [{1}] {2}' -f $off, $e.Id, $m)
    }
}
$dg = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard' -ErrorAction SilentlyContinue
Write-Host ("  DeviceGuard EnableVirtualizationBasedSecurity = {0}" -f $dg.EnableVirtualizationBasedSecurity)
$hvci = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity' -ErrorAction SilentlyContinue
Write-Host ("  HVCI Enabled = {0}" -f $hvci.Enabled)

# ---------------------------------------------------------------- 5
Head '5. 快速启动 / 休眠（决定"关机再开"和"重启"为什么不一样）'
$pw = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -ErrorAction SilentlyContinue
Write-Host ("  HiberbootEnabled（快速启动）= {0}" -f $pw.HiberbootEnabled)
Write-Host ("  HibernateEnabled（休眠）    = {0}" -f (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power').HibernateEnabled)
Write-Host ("  C:\hiberfil.sys 存在 = {0}" -f (Test-Path 'C:\hiberfil.sys'))
$pf = Get-CimInstance Win32_PageFileUsage
foreach ($p in $pf) { Write-Host ("  页面文件 {0} : 已用 {1} MB / 峰值 {2} MB" -f $p.Name, $p.CurrentUsage, $p.PeakUsage) }

Head '6. 预读 / Superfetch 当前状态（我禁用过 SysMain，确认一下影响）'
$pp = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters' -ErrorAction SilentlyContinue
Write-Host ("  EnablePrefetcher  = {0}  (0=关 1=应用 2=引导 3=全开)" -f $pp.EnablePrefetcher)
Write-Host ("  EnableSuperfetch  = {0}" -f $pp.EnableSuperfetch)
Write-Host ("  SysMain 服务状态  = {0}" -f (Get-Service SysMain -ErrorAction SilentlyContinue).Status)
Write-Host ("  C:\Windows\Prefetch 文件数 = {0}" -f @(Get-ChildItem 'C:\Windows\Prefetch' -Force -ErrorAction SilentlyContinue).Count)

Write-Host ''
Write-Host '----- BLINDSPOT-DONE -----'
