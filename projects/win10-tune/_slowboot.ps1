# =====================================================================
#  追查"固定 166 秒等待"到底在等什么（只读）
#    Session1InitDuration 四次开机都是 78.5 秒、Smss 88~96 秒，
#    这不像"算得慢"，像"在等某个东西超时"。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 72); Write-Host "  $t"; Write-Host ('=' * 72) }

# ---------------------------------------------------------------- 1
Head '1. 最近一次开机事件 100 的原始字段（不做单位换算，原样打印）'
$ev = @(Get-WinEvent -LogName 'Microsoft-Windows-Diagnostics-Performance/Operational' -MaxEvents 400)
$b = ($ev | Where-Object { $_.Id -eq 100 } | Select-Object -First 1)
if ($b) {
    Write-Host ("  事件时刻: {0}" -f $b.TimeCreated)
    $x = [xml]$b.ToXml()
    foreach ($n in $x.Event.EventData.Data) {
        Write-Host ("    {0,-40} = {1}" -f $n.Name, $n.'#text')
    }
}

# ---------------------------------------------------------------- 2
Head '2. 机器身份：域还是工作组'
$cs = Get-CimInstance Win32_ComputerSystem
Write-Host ("  Domain            = {0}" -f $cs.Domain)
Write-Host ("  PartOfDomain      = {0}" -f $cs.PartOfDomain)
Write-Host ("  Workgroup         = {0}" -f $cs.Workgroup)
Write-Host ("  UserName          = {0}" -f $cs.UserName)

# ---------------------------------------------------------------- 3
Head '3. 开机时执行的程序 / 脏卷检查'
$sm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
$be = $sm.BootExecute
if ($be) { Write-Host "  BootExecute:"; foreach ($l in $be) { Write-Host ("    {0}" -f $l) } } else { Write-Host '  BootExecute 为空' }
Write-Host ("  SetupExecute      = {0}" -f ($sm.SetupExecute -join ', '))
Write-Host ("  PendingFileRenameOperations 条目数 = {0}" -f @($sm.PendingFileRenameOperations).Count)
Write-Host ''
Write-Host '  fsutil dirty query C:'
$dirty = & fsutil.exe dirty query C: 2>&1 | Out-String
Write-Host ("    {0}" -f $dirty.Trim())

# ---------------------------------------------------------------- 4
Head '4. 是否在"等网络"（无外网机器上的经典坑）'
$wl = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
Write-Host ("  SyncForegroundPolicy        = {0}" -f $wl.SyncForegroundPolicy)
Write-Host ("  GpNetworkStartTimeoutPolicyValue = {0}" -f $wl.GpNetworkStartTimeoutPolicyValue)
Write-Host ("  AutoAdminLogon              = {0}" -f $wl.AutoAdminLogon)
Write-Host ''
Write-Host '  Always wait for the network（组策略）:'
$gp = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\CurrentVersion\Winlogon'
Write-Host ("    SyncForegroundPolicy = {0}" -f $gp.SyncForegroundPolicy)
Write-Host ''
Write-Host '  已映射的网络驱动器（HKCU\Network）:'
$net = Get-ChildItem 'HKCU:\Network'
if ($net) { foreach ($n in $net) {
        $p = Get-ItemProperty $n.PSPath
        Write-Host ("    {0}: -> {1}   (无盘符映射?)" -f $n.PSChildName, $p.RemotePath) } }
else { Write-Host '    （无）' }
Write-Host ''
Write-Host '  开机自启里带网络路径的项（可能卡住）:'
foreach ($k in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
                 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
                 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run')) {
    $p = Get-ItemProperty $k
    if ($p) { foreach ($n in ($p.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' })) {
            if ($n.Value -match '^\\\\|^[A-Za-z]:\\\\') { Write-Host ("    [{0}] {1} = {2}" -f $k.Split('\')[0], $n.Name, $n.Value) } } }
}

# ---------------------------------------------------------------- 5
Head '5. 延迟启动的服务（DelayedAutoStart=1，会把开机拖长）'
$delayed = @()
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' | ForEach-Object {
    $p = Get-ItemProperty $_.PSPath
    if ($p.DelayedAutoStart -eq 1 -and $p.Start -eq 2) {
        $delayed += [PSCustomObject]@{ Name = $_.PSChildName; Display = $p.DisplayName }
    }
}
Write-Host ("  共 {0} 个：" -f $delayed.Count)
foreach ($d in $delayed) { Write-Host ("    {0,-32} {1}" -f $d.Name, $d.Display) }

# ---------------------------------------------------------------- 6
Head '6. 开机后 200 秒内的全量事件时间线（找"空白空档"= 在等超时）'
$bootTime = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Host ("  本次开机时刻: {0}" -f $bootTime)
$t0 = $bootTime
$t1 = $bootTime.AddSeconds(200)

$logs = @('System', 'Application',
          'Microsoft-Windows-GroupPolicy/Operational',
          'Microsoft-Windows-Winlogon/Operational',
          'Microsoft-Windows-Kernel-Boot/Operational',
          'Microsoft-Windows-User Profile Service/Operational',
          'Microsoft-Windows-TaskScheduler/Operational',
          'Microsoft-Windows-Diagnostics-Performance/Operational')

$all = @()
foreach ($lg in $logs) {
    try {
        $got = @(Get-WinEvent -FilterHashtable @{ LogName = $lg; StartTime = $t0; EndTime = $t1 } -ErrorAction Stop)
        if ($got.Count) {
            Write-Host ("  日志 {0,-58} {1} 条" -f $lg, $got.Count)
            $all += $got
        } else { Write-Host ("  日志 {0,-58} 0 条" -f $lg) }
    } catch { Write-Host ("  日志 {0,-58} 读不到（可能未启用）" -f $lg) }
}

Write-Host ''
Write-Host ("  合并后 {0} 条，按时间排序（★ = 与上一条间隔 >= 5 秒）" -f $all.Count)
Write-Host ''
Write-Host ('  {0,-13}{1,-6}{2,-8}{3,-9}{4}' -f '时刻', '间隔', 'ID', '来源', '摘要')
Write-Host ('  ' + ('-' * 120))

$prev = $null
foreach ($e in ($all | Sort-Object TimeCreated)) {
    $gap = ''
    $star = ' '
    if ($prev) {
        $g = ($e.TimeCreated - $prev).TotalSeconds
        if ($g -ge 5) { $star = '★'; $gap = ('+{0:N1}s' -f $g) }
    }
    $prev = $e.TimeCreated
    $off = ($e.TimeCreated - $bootTime).TotalSeconds
    $src = ($e.ProviderName -replace 'Microsoft-Windows-', '')
    if ($src.Length -gt 8) { $src = $src.Substring(0, 8) }
    $m = ($e.Message -replace "`r`n", ' ')
    if ($m.Length -gt 62) { $m = $m.Substring(0, 62) }
    Write-Host ('  {0}{1,-13}{2,-6}{3,-8}{4,-9}{5}' -f $star, ('+{0:N0}s' -f $off), $gap, $e.Id, $src, $m)
}

Write-Host ''
Write-Host '----- SLOWBOOT-DONE -----'
