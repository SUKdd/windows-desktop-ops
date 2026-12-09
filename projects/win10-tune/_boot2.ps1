<#
=====================================================================
  开机慢的根因排查（第二轮）—— 只读
=====================================================================
  重点看：
    * BootExecute（是否有 autochk/chkdsk 挂在每次开机）
    * C: 卷脏位（是否需要 chkdsk）
    * 上次开机后 4 分钟内的 系统/应用程序 错误与警告
    * 服务启动失败 / 超时（7000/7009/7011/7022/7023/7024/7026）
    * 网络相关服务是不是在等超时
=====================================================================
#>

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

function Sec { param([string]$t) Write-Output ''; Write-Output ('=' * 66); Write-Output "  $t"; Write-Output ('=' * 66) }

Sec 'BootExecute / 启动时执行的程序'
try {
    $sm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -ErrorAction SilentlyContinue
    Write-Output ("  BootExecute  : {0}" -f ($sm.BootExecute -join ' | '))
    Write-Output ("  SetupExecute : {0}" -f ($sm.SetupExecute -join ' | '))
    Write-Output ("  PendingFileRenameOperations 数量: {0}" -f (@($sm.PendingFileRenameOperations).Count))
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec 'C: 卷是否需要 chkdsk'
try {
    $out = & fsutil dirty query C: 2>&1
    Write-Output ("  {0}" -f ($out -join ' '))
} catch { Write-Output ("  fsutil 失败: {0}" -f $_.Exception.Message) }

Sec '上次开机后 5 分钟内的 系统日志（错误/警告）统计'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
    Write-Output ("  开机时间: {0}" -f $boot)
    $evs = @(Get-WinEvent -FilterHashtable @{
        LogName = 'System'; StartTime = $boot; EndTime = $boot.AddMinutes(5); Level = 1,2,3
    } -ErrorAction SilentlyContinue)
    Write-Output ("  共 {0} 条" -f $evs.Count)
    Write-Output ''
    Write-Output ("    {0,7} {1,-46} {2,5}" -f 'ID', '来源', '次数')
    Write-Output ('    ' + ('-' * 62))
    $evs | Group-Object Id, ProviderName | Sort-Object Count -Descending | Select-Object -First 25 | ForEach-Object {
        $parts = $_.Name -split ', '
        Write-Output ("    {0,7} {1,-46} {2,5}" -f $parts[0], $parts[1], $_.Count)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '其中关于"服务/超时"的具体内容（最多 25 条）'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
    $evs = @(Get-WinEvent -FilterHashtable @{
        LogName = 'System'; StartTime = $boot; EndTime = $boot.AddMinutes(5); Level = 1,2,3
    } -ErrorAction SilentlyContinue |
        Where-Object { $_.Id -in 7000,7009,7011,7022,7023,7024,7026,7031,7034,7043,219,129,153,157,98,140,1001,20,21,22,107,10016 } |
        Select-Object -First 25)
    if ($evs.Count -eq 0) { Write-Output '  （没有匹配的事件）' }
    foreach ($e in $evs) {
        $msg = ($e.Message -replace "`r`n", ' ' -replace "`n", ' ')
        if ($msg.Length -gt 150) { $msg = $msg.Substring(0, 150) + '...' }
        Write-Output ("  [{0}] {1}" -f $e.Id, $e.ProviderName)
        Write-Output ("       {0}" -f $msg)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '网络相关服务的状态（无外网机器上常见卡点）'
try {
    foreach ($n in @('NlaSvc','netprofm','Dnscache','Dhcp','WinHttpAutoProxySvc','Wcmsvc','UsoSvc','DoSvc','wlidsvc','WpnService','TokenBroker','CDPSvc','LicenseManager','ClipSVC','InstallService','W32Time','EventLog','TrustedInstaller','UsoSvc')) {
        $s = Get-Service -Name $n -ErrorAction SilentlyContinue
        if ($s) { Write-Output ("  {0,-24} {1,-9} 启动类型={2}" -f $s.Name, $s.Status, $s.StartType) }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '有没有"正在等更新"的迹象'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
    $wu = @(Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$boot; Level=1,2,3} -ErrorAction SilentlyContinue |
            Where-Object { $_.ProviderName -match 'WindowsUpdateClient|BITS|UsoSvc|UpdateOrchestrator' } |
            Select-Object -First 10)
    Write-Output ("  更新相关事件 {0} 条" -f $wu.Count)
    foreach ($e in $wu) {
        $m = ($e.Message -replace "`r`n", ' '); if ($m.Length -gt 130) { $m = $m.Substring(0,130) + '...' }
        Write-Output ("  [{0}] {1}  {2}" -f $e.Id, $e.ProviderName, $m)
    }
    Write-Output ''
    Write-Output ("  UsoSvc(更新协调器) 状态: {0}" -f (Get-Service UsoSvc -ErrorAction SilentlyContinue).Status)
    $pf = Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'
    Write-Output ("  等待重启: {0}" -f $pf)
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '启动类型为"自动"的服务里，有多少在开机时启动失败过'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
    $f = @(Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$boot; Id=7000,7009,7011,7022,7023,7024,7026,7031,7034,7043} -ErrorAction SilentlyContinue)
    Write-Output ("  共 {0} 条服务异常事件" -f $f.Count)
    foreach ($e in $f) {
        $m = ($e.Message -replace "`r`n", ' '); if ($m.Length -gt 140) { $m = $m.Substring(0,140) + '...' }
        Write-Output ("  [{0}] {1}" -f $e.Id, $m)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Write-Output ''
Write-Output '===== 第二轮结束 ====='
