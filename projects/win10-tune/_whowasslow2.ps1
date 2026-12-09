# =====================================================================
#  第二轮：把上一轮崩掉的部分补上，并针对"固定 110 秒等待"加探针
#
#  上一轮的教训：_whowasslow.ps1 在第 4 节读 Kernel-ShimEngine/Debug 时抛异常，
#  整个脚本中止，第 5 节（挂起更新/待重启）根本没跑。
#  所以这一轮：
#    1) 每一节都包在 try/catch 里，谁崩都不影响别人；
#    2) 分析/调试日志一律 -Oldest；
#    3) 最关键的"挂起更新"提到前面。
#
#  针对"固定等待"的常见来源，新增探针：
#    - 自动登录（AutoAdminLogon）—— 会自动加载用户配置文件
#    - 关机清理页面文件（ClearPageFileAtShutdown）—— 能解释 25 秒关机
#    - 映射盘 / 网络路径启动项 —— 固定 30/60 秒超时的经典来源
#    - 登录/组策略/用户配置文件服务的实际耗时
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$wa   = $boot.AddSeconds(4)
$wb   = $boot.AddSeconds(140)

# =====================================================================
Head '1. 基本事实'
try {
    Write-Host ("  本次开机时刻      : {0}" -f $boot.ToString('yyyy-MM-dd HH:mm:ss'))
    Write-Host ("  已运行            : {0:N1} 小时" -f ((Get-Date) - $boot).TotalHours)
    $cs = Get-CimInstance Win32_ComputerSystem
    Write-Host ("  域/工作组         : Domain={0}  PartOfDomain={1}  Workgroup={2}" -f $cs.Domain, $cs.PartOfDomain, $cs.Workgroup)
    $pw = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
    Write-Host ("  快速启动 HiberbootEnabled = {0}" -f $pw.HiberbootEnabled)
    $pp = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management\PrefetchParameters'
    Write-Host ("  预读 EnablePrefetcher={0}  EnableSuperfetch={1}  (0关 1应用 2引导 3全开)" -f $pp.EnablePrefetcher, $pp.EnableSuperfetch)
    $mm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management'
    Write-Host ("  ClearPageFileAtShutdown = {0}   (1 = 关机时擦页面文件，会拖长关机)" -f $mm.ClearPageFileAtShutdown)

    Sub '自动登录设置（开着的话，开机就必然要走完整的用户配置文件加载）'
    $wl = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
    Write-Host ("  AutoAdminLogon    = {0}" -f $wl.AutoAdminLogon)
    Write-Host ("  DefaultUserName   = {0}" -f $wl.DefaultUserName)
    Write-Host ("  DefaultDomainName = {0}" -f $wl.DefaultDomainName)
    Write-Host ("  AutoLogonCount    = {0}" -f $wl.AutoLogonCount)
    Write-Host ("  Winlogon 自定义脚本 Userinit / Shell = {0} / {1}" -f $wl.Userinit, $wl.Shell)
    Write-Host ("  GpNetworkStartTimeoutPolicyValue = {0}" -f $wl.GpNetworkStartTimeoutPolicyValue)

    Sub '关机等待相关超时（决定关机时会不会干等）'
    $d = Get-ItemProperty 'HKCU:\Control Panel\Desktop'
    Write-Host ("  HungAppTimeout            = {0} ms" -f $d.HungAppTimeout)
    Write-Host ("  WaitToKillAppTimeout      = {0} ms" -f $d.WaitToKillAppTimeout)
    Write-Host ("  AutoEndTasks              = {0}" -f $d.AutoEndTasks)
    $s = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control'
    Write-Host ("  WaitToKillServiceTimeout  = {0} ms" -f $s.WaitToKillServiceTimeout)
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '2. 事件 100 全字段表（最近 8 次开机，逐字段逐次对比）'
try {
    $log = 'Microsoft-Windows-Diagnostics-Performance/Operational'
    $b100 = @(Get-WinEvent -LogName $log -MaxEvents 400 -ErrorAction SilentlyContinue |
              Where-Object { $_.Id -eq 100 } | Sort-Object TimeCreated -Descending | Select-Object -First 8)

    $rows = @()      # 每次开机一个 hashtable
    $labels = @()
    foreach ($e in $b100) {
        $x = [xml]$e.ToXml()
        $h = @{}
        foreach ($n in $x.Event.EventData.Data) { $h[$n.Name] = $n.'#text' }
        $rows += $h
        $labels += $e.TimeCreated.ToString('MM-dd HH:mm')
    }
    Write-Host ("  取到 {0} 次开机记录" -f $rows.Count)
    if ($rows.Count) {
        # 字段全集（按第一次出现的顺序）
        $keys = New-Object System.Collections.ArrayList
        foreach ($r in $rows) { foreach ($k in $r.Keys) { if (-not $keys.Contains($k)) { [void]$keys.Add($k) } } }

        Write-Host ''
        $hdr = '  {0,-38}' -f '字段'
        foreach ($l in $labels) { $hdr += ('{0,12}' -f $l) }
        Write-Host $hdr
        Write-Host ('  ' + ('-' * (38 + 12 * $labels.Count)))
        foreach ($k in $keys) {
            $line = '  {0,-38}' -f $k
            foreach ($r in $rows) {
                $v = ''
                if ($r.ContainsKey($k)) { $v = [string]$r[$k] }
                if ($v.Length -gt 11) { $v = $v.Substring(0, 11) }
                $line += ('{0,12}' -f $v)
            }
            Write-Host $line
        }
        Write-Host ''
        Write-Host '  >>> 换算成秒（只挑关键阶段）:'
        foreach ($k in @('BootTime','MainPathBootTime','BootKernelInitTime','BootDriverInitTime','BootDevicesInitTime','BootSmssInitTime','Session0InitDuration','Session1InitDuration','BootExplorerInitTime','BootPostBootTime','OtherLogonInitActivityDuration','BootPrefetchInitTime')) {
            $line = '  {0,-38}' -f $k
            foreach ($r in $rows) {
                $v = ''
                if ($r.ContainsKey($k) -and $r[$k]) {
                    $n = 0.0
                    if ([double]::TryParse($r[$k], [ref]$n)) { $v = ('{0:N1}s' -f ($n / 1000)) } else { $v = [string]$r[$k] }
                }
                $line += ('{0,12}' -f $v)
            }
            Write-Host $line
        }
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '3. 【上一轮漏掉的一节】挂起的更新 / 待重启'
Write-Host '  待重启会让开机时做服务操作(TrustedInstaller/CSI)，造成固定等待。'
try {
    $chk = [ordered]@{
        'CBS\RebootPending'           = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending'
        'CBS\PackagesPending'         = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\PackagesPending'
        'CBS\RebootInProgress'        = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootInProgress'
        'WU\RebootRequired'           = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'
        'WU\PostRebootReporting'      = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\PostRebootReporting'
        'Setup\Upgrade'               = 'HKLM:\SYSTEM\Setup\Upgrade'
        'Setup\Status\ChildCompletion'= 'HKLM:\SYSTEM\Setup\Status\ChildCompletion'
    }
    foreach ($k in $chk.Keys) { Write-Host ("  {0,-30} = {1}" -f $k, (Test-Path $chk[$k])) }

    Sub 'CBS 目录下到底有哪些子键（RebootPending 之外还有没有别的）'
    $cbs = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing'
    $subs = @(Get-ChildItem $cbs -ErrorAction SilentlyContinue | Select-Object -ExpandProperty PSChildName)
    Write-Host ("  {0} 个子键: {1}" -f $subs.Count, ($subs -join ', '))

    Sub 'PendingFileRenameOperations（待重启改名/删文件清单）'
    $v = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name PendingFileRenameOperations).PendingFileRenameOperations
    Write-Host ("  共 {0} 条" -f @($v).Count)
    foreach ($l in @($v)) { if ($l) { Write-Host ("      {0}" -f $l) } }

    Sub '更新相关服务当前状态'
    foreach ($s in @('TrustedInstaller','wuauserv','UsoSvc','DoSvc','BITS','WaaSMedicSvc','sppsvc')) {
        $sv = Get-Service -Name $s -ErrorAction SilentlyContinue
        if ($sv) { Write-Host ("    {0,-18} {1,-10} {2}" -f $s, $sv.Status, $sv.StartType) }
        else     { Write-Host ("    {0,-18} (不存在)" -f $s) }
    }

    Sub 'CBS.log / WindowsUpdate.log 最后写入时间（有没有在开机时活动过）'
    foreach ($f in @('C:\Windows\Logs\CBS\CBS.log','C:\Windows\Logs\DISM\dism.log','C:\Windows\WindowsUpdate.log')) {
        if (Test-Path $f) {
            $i = Get-Item $f
            Write-Host ("    {0,-46} {1:N1} MB  最后写入 {2}" -f $f, ($i.Length / 1MB), $i.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
        } else {
            Write-Host ("    {0,-46} (不存在)" -f $f)
        }
    }

    Sub 'WindowsUpdateClient / Setup 日志最近 10 条'
    foreach ($lg in @('Microsoft-Windows-WindowsUpdateClient/Operational','Microsoft-Windows-Servicing/Operational')) {
        $c = @(Get-WinEvent -LogName $lg -MaxEvents 10 -ErrorAction SilentlyContinue)
        Write-Host ("    {0} : {1} 条" -f $lg, $c.Count)
        foreach ($e in ($c | Sort-Object TimeCreated -Descending)) {
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 88) { $m = $m.Substring(0, 88) }
            Write-Host ("      [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
        }
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '4. 关机为什么花了 25 秒（事件 200 全字段 + 谁发起的关机）'
try {
    $log = 'Microsoft-Windows-Diagnostics-Performance/Operational'
    $e200 = @(Get-WinEvent -LogName $log -MaxEvents 400 -ErrorAction SilentlyContinue |
              Where-Object { $_.Id -eq 200 } | Sort-Object TimeCreated -Descending | Select-Object -First 3)
    foreach ($e in $e200) {
        Write-Host ''
        Write-Host ("  === [{0}] {1}" -f $e.Id, $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss.fff')) -ForegroundColor Cyan
        $x = [xml]$e.ToXml()
        foreach ($n in $x.Event.EventData.Data) {
            $v = [string]$n.'#text'
            if ($v.Length -gt 110) { $v = $v.Substring(0, 110) + '...' }
            Write-Host ("      {0,-38} = {1}" -f $n.Name, $v)
        }
    }
    Sub 'System 日志：6006 干净关机 / 6008 意外关机 / 1074 谁发起的 / 6013 开机耗时'
    $sys = @(Get-WinEvent -LogName System -MaxEvents 600 -ErrorAction SilentlyContinue |
             Where-Object { $_.Id -in 6005,6006,6008,6013,1074 } | Sort-Object TimeCreated -Descending | Select-Object -First 14)
    foreach ($e in $sys) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 96) { $m = $m.Substring(0, 96) }
        Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '5. 登录 / 会话相关日志在开机窗口里说了什么（+4s ~ +140s）'
try {
    $logs = @(
        'Microsoft-Windows-Winlogon/Operational',
        'Microsoft-Windows-Winlogon/Diagnostic',
        'Microsoft-Windows-GroupPolicy/Operational',
        'Microsoft-Windows-User Profile Service/Operational',
        'Microsoft-Windows-Kernel-PnP/Configuration',
        'Microsoft-Windows-SmbClient/Connectivity',
        'Microsoft-Windows-NCSI/Operational',
        'Microsoft-Windows-TaskScheduler/Operational',
        'Microsoft-Windows-Kernel-Boot/Operational',
        'Microsoft-Windows-Kernel-Processor-Power/Diagnostic'
    )
    foreach ($lg in $logs) {
        $c = @(Get-WinEvent -FilterHashtable @{ LogName = $lg; StartTime = $wa; EndTime = $wb } -MaxEvents 60 -ErrorAction SilentlyContinue)
        Write-Host ''
        Write-Host ("  {0} : {1} 条" -f $lg, $c.Count)
        foreach ($e in ($c | Sort-Object TimeCreated | Select-Object -First 14)) {
            $off = ($e.TimeCreated - $boot).TotalSeconds
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 84) { $m = $m.Substring(0, 84) }
            Write-Host ('    +{0,-7:N1}s [{1,-6}] {2}' -f $off, $e.Id, $m)
        }
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '6. 网络等待 / 映射盘（固定 30/60 秒超时的经典来源）'
try {
    Sub '当前映射的网络盘'
    $smb = @(Get-SmbMapping -ErrorAction SilentlyContinue)
    Write-Host ("  Get-SmbMapping: {0} 条" -f $smb.Count)
    foreach ($m in $smb) { Write-Host ("    {0} -> {1}  {2}" -f $m.LocalPath, $m.RemotePath, $m.Status) }

    Sub '注册表里的持久映射盘 HKCU:\Network'
    $nw = @(Get-ChildItem 'HKCU:\Network' -ErrorAction SilentlyContinue)
    Write-Host ("  {0} 条" -f $nw.Count)
    foreach ($d in $nw) {
        $p = Get-ItemProperty $d.PSPath -ErrorAction SilentlyContinue
        Write-Host ("    {0} -> {1}" -f $d.PSChildName, $p.RemotePath)
    }

    Sub '启动项 / Run 键里有没有引用网络路径(\\ 开头)或不存在的东西'
    $runKeys = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
    )
    foreach ($rk in $runKeys) {
        $p = Get-ItemProperty $rk -ErrorAction SilentlyContinue
        if (-not $p) { continue }
        foreach ($n in $p.PSObject.Properties) {
            if ($n.Name -like 'PS*') { continue }
            $val = [string]$n.Value
            $flag = ''
            if ($val -match '^\\\\') { $flag = '  <<< 网络路径！' }
            Write-Host ("    [{0}] {1} = {2}{3}" -f ($rk -replace '.*\\',''), $n.Name, $val, $flag)
        }
    }
    $sf = @("$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup", "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Startup")
    foreach ($d in $sf) {
        $f = @(Get-ChildItem $d -Force -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' })
        Write-Host ("    启动文件夹 {0} : {1} 个文件" -f $d, $f.Count)
        foreach ($x in $f) { Write-Host ("        {0}" -f $x.Name) }
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '7. Windows 自己点名"慢"的组件（101 启动应用 / 102 驱动 / 103 服务 / 104 组件 / 108 设备 / 110 会话）'
try {
    $log = 'Microsoft-Windows-Diagnostics-Performance/Operational'
    $ev = @(Get-WinEvent -LogName $log -MaxEvents 400 -ErrorAction SilentlyContinue)
    $named = @($ev | Where-Object { $_.Id -in 101,102,103,104,106,107,108,109,110 } |
               Sort-Object TimeCreated -Descending | Select-Object -First 40)
    Write-Host ("  共 {0} 条" -f $named.Count)
    Write-Host ''
    Write-Host ('  {0,-17}{1,-6}{2,-36}{3,11}{4,11}' -f '时间', 'ID', '被点名的组件', '耗时(ms)', '退化(ms)')
    Write-Host ('  ' + ('-' * 88))
    foreach ($e in $named) {
        $x = [xml]$e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = [string]$n.'#text' }
        $name = ''
        foreach ($k in @('Name','FriendlyName','FileName','ServiceName','DeviceName','ApplicationName','Component')) {
            if ($d.ContainsKey($k) -and $d[$k]) { $name = $d[$k]; break }
        }
        $tot = ''; $deg = ''
        foreach ($k in @('TotalTime','Duration','TotalTimeMs')) { if ($d.ContainsKey($k)) { $tot = $d[$k]; break } }
        foreach ($k in @('DegradationTime','Degradation')) { if ($d.ContainsKey($k)) { $deg = $d[$k]; break } }
        if ($name.Length -gt 34) { $name = $name.Substring(0, 34) }
        Write-Host ('  {0,-17}{1,-6}{2,-36}{3,11}{4,11}' -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $e.Id, $name, $tot, $deg)
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '8. Kernel-ShimEngine（兼容性垫片 —— 坏垫片会让进程启动极慢）'
Write-Host '  注意：分析/调试日志只能 -Oldest 向前读，所以这里做了兜底。'
try {
    foreach ($lg in @('Microsoft-Windows-Kernel-ShimEngine/Operational','Microsoft-Windows-Kernel-ShimEngine/Debug')) {
        $c = @()
        try { $c = @(Get-WinEvent -LogName $lg -MaxEvents 30 -ErrorAction Stop) }
        catch {
            try { $c = @(Get-WinEvent -LogName $lg -Oldest -MaxEvents 3000 -ErrorAction Stop) } catch { $c = @() }
        }
        Write-Host ''
        Write-Host ("  {0} : {1} 条" -f $lg, $c.Count)
        foreach ($e in ($c | Sort-Object TimeCreated -Descending | Select-Object -First 8)) {
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 96) { $m = $m.Substring(0, 96) }
            Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
        }
    }
} catch { Write-Host ("  !! 本节出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- WHOWASSLOW2-DONE -----'
