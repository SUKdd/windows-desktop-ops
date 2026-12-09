# =====================================================================
#  第三轮：
#    A) 查清每次开机给 storahci.sys 打的那个"填充程序"到底是什么
#       —— 给 AHCI 存储驱动打垫片，是"每次磁盘 I/O 都被加料"的典型嫌疑
#    B) 补跑上一轮第 5 节剩下的日志（这次每个日志单独 try/catch）
#    C) 精确定位 csrss(session1) 那 78 秒：枚举 +10s ~ +95s 窗口内所有日志
#    D) 机器上有没有装过"驱动大师/驱动精灵/鲁大师"这类会写注册表的优化工具
#
#  上一轮的教训：把一整节包在一个 try/catch 里，一个日志崩了后面全不跑。
#  这一轮所有循环体都单独 try/catch。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime

# =====================================================================
Head 'A. storahci.sys 的"填充程序"是什么（全字段 + 注册表来源）'
try {
    $lg = 'Microsoft-Windows-Kernel-ShimEngine/Operational'
    $e3 = @(Get-WinEvent -LogName $lg -MaxEvents 60 -ErrorAction SilentlyContinue | Where-Object { $_.Id -eq 3 })
    Write-Host ("  事件 ID 3（应用填充程序）共 {0} 条，最早 {1}" -f $e3.Count, ($e3 | Sort-Object TimeCreated | Select-Object -First 1).TimeCreated)

    Sub '最近一条的完整正文 + 全部结构化字段'
    $one = $e3 | Sort-Object TimeCreated -Descending | Select-Object -First 1
    if ($one) {
        Write-Host ("  [{0}] {1}" -f $one.Id, $one.TimeCreated)
        Write-Host '  正文:'
        foreach ($l in ($one.Message -split "`r`n")) { Write-Host ("      {0}" -f $l) }
        Write-Host '  字段:'
        $x = [xml]$one.ToXml()
        foreach ($n in $x.Event.EventData.Data) { Write-Host ("      {0,-16} = {1}" -f $n.Name, $n.'#text') }
    }

    Sub '全部被点名的驱动（按次数）'
    $all = @()
    foreach ($e in $e3) { $all += [regex]::Match($e.Message, '\[(.+?)\]').Groups[1].Value }
    $all | Group-Object | Sort-Object Count -Descending | ForEach-Object { Write-Host ("      {0,-40} {1} 次" -f $_.Name, $_.Count) }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

try {
    Sub '驱动填充程序的注册表来源：HKLM\SYSTEM\CurrentControlSet\Control\Compatibility\Driver'
    $cd = 'HKLM:\SYSTEM\CurrentControlSet\Control\Compatibility\Driver'
    if (Test-Path $cd) {
        $subs = @(Get-ChildItem $cd -Recurse -ErrorAction SilentlyContinue)
        Write-Host ("  子键 {0} 个:" -f $subs.Count)
        foreach ($k in $subs) {
            Write-Host ("    [{0}]" -f $k.Name)
            $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
            if ($p) {
                foreach ($n in $p.PSObject.Properties) {
                    if ($n.Name -like 'PS*') { continue }
                    Write-Host ("        {0} = {1}" -f $n.Name, $n.Value)
                }
            }
        }
    } else { Write-Host '  (不存在)' }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

try {
    Sub '全盘搜注册表里出现 storahci / 那个 GUID 的地方'
    $guid = '434abafd'
    $roots = @(
        'HKLM:\SYSTEM\CurrentControlSet\Control\Compatibility',
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\AppCompatFlags',
        'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags',
        'HKLM:\SYSTEM\CurrentControlSet\Services\storahci',
        'HKLM:\SYSTEM\CurrentControlSet\Services\storport'
    )
    $hits = 0
    foreach ($r in $roots) {
        if (-not (Test-Path $r)) { continue }
        foreach ($k in @(Get-ChildItem $r -Recurse -ErrorAction SilentlyContinue)) {
            $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
            if (-not $p) { continue }
            foreach ($n in $p.PSObject.Properties) {
                if ($n.Name -like 'PS*') { continue }
                $v = [string]$n.Value
                if ($n.Name -match $guid -or $v -match $guid -or $n.Name -match 'storahci' -or $v -match 'storahci') {
                    Write-Host ("    {0}" -f ($k.Name -replace '^HKEY_LOCAL_MACHINE','HKLM'))
                    Write-Host ("        {0} = {1}" -f $n.Name, $v)
                    $hits++
                }
            }
        }
    }
    Write-Host ("  命中 {0} 处" -f $hits)
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

try {
    Sub 'AppPatch 目录（垫片数据库文件）'
    foreach ($d in @('C:\Windows\AppPatch','C:\Windows\AppPatch\Custom','C:\Windows\AppPatch\Custom\Custom64')) {
        if (-not (Test-Path $d)) { Write-Host ("    {0}  (不存在)" -f $d); continue }
        $f = @(Get-ChildItem $d -File -ErrorAction SilentlyContinue)
        Write-Host ("    {0} : {1} 个文件" -f $d, $f.Count)
        foreach ($x in $f) { Write-Host ("        {0,-34} {1,10:N0} B  {2}" -f $x.Name, $x.Length, $x.LastWriteTime.ToString('yyyy-MM-dd')) }
    }
    Sub 'InstalledSDB（注册表里登记的垫片库）'
    $isdb = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\AppCompatFlags\InstalledSDB'
    if (Test-Path $isdb) {
        foreach ($k in @(Get-ChildItem $isdb -ErrorAction SilentlyContinue)) {
            $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
            Write-Host ("    {0}" -f $k.PSChildName)
            foreach ($n in $p.PSObject.Properties) { if ($n.Name -notlike 'PS*') { Write-Host ("        {0} = {1}" -f $n.Name, $n.Value) } }
        }
    } else { Write-Host '    (不存在)' }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'B. 上一轮没跑完的登录/会话日志（每个日志单独兜底）'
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
    'Microsoft-Windows-Kernel-Processor-Power/Diagnostic',
    'Microsoft-Windows-Win32k/Operational',
    'Microsoft-Windows-Win32k/Diagnostic',
    'Microsoft-Windows-Security-SPP/Operational',
    'Microsoft-Windows-DeviceSetupManager/Operational'
)
foreach ($lg in $logs) {
    try {
        $c = @()
        try { $c = @(Get-WinEvent -LogName $lg -MaxEvents 40 -ErrorAction Stop) }
        catch { try { $c = @(Get-WinEvent -LogName $lg -Oldest -MaxEvents 4000 -ErrorAction Stop) } catch { $c = @() } }
        Write-Host ''
        Write-Host ("  {0} : {1} 条" -f $lg, $c.Count)
        $inWin = @($c | Where-Object { $_.TimeCreated -ge $boot -and $_.TimeCreated -le $boot.AddSeconds(140) })
        if ($inWin.Count) {
            Write-Host ("    >>> 开机窗口内有 {0} 条:" -f $inWin.Count)
            foreach ($e in ($inWin | Sort-Object TimeCreated | Select-Object -First 16)) {
                $off = ($e.TimeCreated - $boot).TotalSeconds
                $m = ($e.Message -replace "`r`n", ' ')
                if ($m.Length -gt 82) { $m = $m.Substring(0, 82) }
                Write-Host ('      +{0,-7:N1}s [{1,-6}] {2}' -f $off, $e.Id, $m)
            }
        }
    } catch { Write-Host ("  {0} : !! {1}" -f $lg, $_.Exception.Message) }
}

# =====================================================================
Head 'C. 精确定位：+10s ~ +95s 这 85 秒里，全机器还有哪个日志在说话'
Write-Host '  （csrss(session1) 在 +12s 启动，winlogon 在 +90s 才启动，中间没有进程被创建）'
try {
    $wa = $boot.AddSeconds(10)
    $wb = $boot.AddSeconds(96)
    $all = @(Get-WinEvent -ListLog * -ErrorAction SilentlyContinue |
             Where-Object { $_.IsEnabled -and $_.RecordCount -gt 0 } | Sort-Object LogName)
    Write-Host ("  已启用且有记录的日志 {0} 个，逐个查窗口..." -f $all.Count)
    $flat = @()
    $n = 0
    foreach ($lg in $all) {
        $n++
        if ($n % 40 -eq 0) { Write-Host ("      ... {0}/{1}" -f $n, $all.Count) }
        try {
            $e = @(Get-WinEvent -FilterHashtable @{ LogName = $lg.LogName; StartTime = $wa; EndTime = $wb } -MaxEvents 300 -ErrorAction Stop)
            foreach ($x in $e) { $flat += $x }
        } catch { }
    }
    Write-Host ''
    Write-Host ("  窗口内事件共 {0} 条" -f $flat.Count)
    if ($flat.Count) {
        Write-Host ''
        Write-Host ('  {0,-9}{1,-8}{2,-7}{3,-30}{4}' -f '距开机', '间隔', 'ID', '来源', '摘要')
        Write-Host ('  ' + ('-' * 124))
        $prev = $null
        foreach ($e in ($flat | Sort-Object TimeCreated)) {
            $gap = ''; $star = ' '
            if ($prev) {
                $g = ($e.TimeCreated - $prev).TotalSeconds
                if ($g -ge 2) { $star = '★'; $gap = ('+{0:N1}s' -f $g) }
            }
            $prev = $e.TimeCreated
            $off = ($e.TimeCreated - $boot).TotalSeconds
            $src = ($e.ProviderName -replace 'Microsoft-Windows-', '')
            if ($src.Length -gt 28) { $src = $src.Substring(0, 28) }
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 56) { $m = $m.Substring(0, 56) }
            Write-Host ('  {0}{1,-9}{2,-8}{3,-7}{4,-30}{5}' -f $star, ('+{0:N0}s' -f $off), $gap, $e.Id, $src, $m)
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'D. 装过哪些"优化/驱动/安全"类工具（它们会往注册表写东西）'
try {
    $keys = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    $apps = @()
    foreach ($k in $keys) {
        foreach ($p in @(Get-ItemProperty $k -ErrorAction SilentlyContinue)) {
            if ($p.DisplayName) {
                $apps += [PSCustomObject]@{
                    Name = [string]$p.DisplayName
                    Pub  = [string]$p.Publisher
                    Date = [string]$p.InstallDate
                    Loc  = [string]$p.InstallLocation
                }
            }
        }
    }
    $apps = @($apps | Sort-Object Name -Unique)
    Write-Host ("  已安装程序共 {0} 个" -f $apps.Count)
    Sub '可疑：优化 / 驱动 / 加速 / 安全 类'
    $pat = '优化|大师|精灵|驱动|加速|安全|管家|卫士|清理|提速|Turbo|Booster|Cleaner|Optimizer|Tune|Master|Driver|Speed|Wise|Advanced SystemCare|CCleaner|360|腾讯|金山|鲁大师|魔方|SoftCnKiller'
    $hit = @($apps | Where-Object { $_.Name -match $pat -or $_.Pub -match $pat })
    if ($hit.Count) {
        foreach ($a in $hit) { Write-Host ("    {0,-46} | {1,-24} | {2}" -f $a.Name, $a.Pub, $a.Date) }
    } else { Write-Host '    (没有命中)' }
    Sub '全部程序清单'
    foreach ($a in $apps) { Write-Host ("    {0,-46} | {1,-24} | {2}" -f $a.Name, $a.Pub, $a.Date) }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- WHOWASSLOW3-DONE -----'
