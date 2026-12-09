# =====================================================================
#  第四轮：盯住"会话 1 初始化里的 78.5 秒"
#
#  已知事实：
#    - csrss(session1) 在 +12s 创建，winlogon 在 +91s 才创建，中间 78.5s 全机器静默
#    - Session1InitDuration = 78.5s，三个月八次开机波动 100ms  → 确定性等待
#    - win32k 的会话初始化就是在这段里做的，而字体子系统是 win32k 会话初始化的一部分
#    - 本机字体：343 个文件 / 445.9 MB（正常 Win10 约 200 个 / 150 MB）
#
#  这一轮要拿到：
#    1. 字体到底有多少、在哪儿（系统级 / 用户级分开数）
#    2. 字体缓存是不是每次开机都在重建（比 mtime 和开机时间）
#    3. 实测：把全部字体读一遍要多久、SSD 实际吞吐多少 MB/s
#    4. 显卡驱动（Intel + AMD 两套驱动都在？）
#    5. 磁盘错误事件全历史（7/9/11/15/51/129/153）
#    6. SSD 寿命/可靠性计数器
#    7. 4688：+12s 和 +91s 那 6 个进程到底是谁
#    8. 已注册的 WMI Autologger 会话
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime

# =====================================================================
Head '1. 字体清单（系统级 vs 用户级分开数）'
try {
    $dirs = [ordered]@{
        '系统字体 C:\Windows\Fonts'                    = 'C:\Windows\Fonts'
        '用户字体 %LOCALAPPDATA%\Microsoft\Windows\Fonts' = "$env:LOCALAPPDATA\Microsoft\Windows\Fonts"
        'FontCache 目录'                               = 'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache'
    }
    foreach ($k in $dirs.Keys) {
        $d = $dirs[$k]
        if (-not (Test-Path $d)) { Write-Host ("  {0,-52} (不存在)" -f $k); continue }
        $f = @(Get-ChildItem $d -File -Force -ErrorAction SilentlyContinue)
        $sz = 0; foreach ($x in $f) { $sz += $x.Length }
        Write-Host ("  {0,-52} {1,5} 个文件  {2,10:N1} MB" -f $k, $f.Count, ($sz / 1MB))
    }

    Sub '注册表登记的字体条目数'
    foreach ($rk in @(
        'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts',
        'HKCU:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
    )) {
        $p = Get-ItemProperty $rk -ErrorAction SilentlyContinue
        $c = 0
        if ($p) { $c = @($p.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' }).Count }
        Write-Host ("  {0,-60} {1} 条" -f $rk, $c)
    }

    Sub '字体文件按大小 Top 20（有没有超大/重复的）'
    $all = @(Get-ChildItem 'C:\Windows\Fonts' -File -Force -ErrorAction SilentlyContinue | Sort-Object Length -Descending | Select-Object -First 20)
    foreach ($x in $all) { Write-Host ("    {0,-40} {1,10:N0} B" -f $x.Name, $x.Length) }

    Sub '按扩展名分布'
    @(Get-ChildItem 'C:\Windows\Fonts' -File -Force -ErrorAction SilentlyContinue) |
        Group-Object Extension | Sort-Object Count -Descending |
        ForEach-Object { Write-Host ("    {0,-8} {1,5} 个  {2,10:N1} MB" -f $_.Name, $_.Count, ((($_.Group | Measure-Object Length -Sum).Sum) / 1MB)) }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '2. 字体缓存是不是每次开机都在重建（mtime 对比开机时间）'
Write-Host ("  本次开机时间 = {0}" -f $boot.ToString('yyyy-MM-dd HH:mm:ss'))
try {
    $fc = 'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache'
    if (Test-Path $fc) {
        foreach ($x in @(Get-ChildItem $fc -Recurse -File -Force -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 20)) {
            $mins = [Math]::Abs(($x.LastWriteTime - $boot).TotalMinutes)
            $tag = ''
            if ($mins -lt 10) { $tag = '   <<<< 就在本次开机前后写入！' }
            Write-Host ("    {0,-40} {1,12:N0} B  {2}  (距开机 {3:N1} 分){4}" -f $x.Name, $x.Length, $x.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'), $mins, $tag)
        }
    } else { Write-Host '  FontCache 目录不存在' }

    Sub '字体缓存服务状态'
    foreach ($s in @('FontCache','FontCache3.0.0.0')) {
        $sv = Get-Service -Name $s -ErrorAction SilentlyContinue
        if ($sv) { Write-Host ("    {0,-20} {1,-10} {2}" -f $s, $sv.Status, $sv.StartType) }
    }
    Sub '字体相关注册表（Font Management / 缓存版本）'
    foreach ($rk in @(
        'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Font Management',
        'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontCache',
        'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Font Drivers'
    )) {
        Write-Host ("    {0} : 存在={1}" -f $rk, (Test-Path $rk))
        if (Test-Path $rk) {
            foreach ($k in @(Get-ChildItem $rk -ErrorAction SilentlyContinue)) {
                $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
                foreach ($n in $p.PSObject.Properties) {
                    if ($n.Name -like 'PS*') { continue }
                    $v = [string]$n.Value
                    if ($v.Length -gt 60) { $v = $v.Substring(0, 60) + '...' }
                    Write-Host ("        {0}\{1} = {2}" -f $k.PSChildName, $n.Name, $v)
                }
            }
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '3. 实测：把全部字体读一遍要多久 / C 盘实际吞吐'
try {
    $fonts = @(Get-ChildItem 'C:\Windows\Fonts' -File -Force -ErrorAction SilentlyContinue)
    $total = 0; foreach ($x in $fonts) { $total += $x.Length }
    Write-Host ("  待读总量 {0:N1} MB / {1} 个文件" -f ($total / 1MB), $fonts.Count)

    foreach ($pass in 1, 2) {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $n = 0; $rd = 0
        foreach ($f in $fonts) {
            try {
                $fs = [System.IO.File]::OpenRead($f.FullName)
                $buf = New-Object byte[] 8192
                while ($true) {
                    $r = $fs.Read($buf, 0, $buf.Length)
                    if ($r -le 0) { break }
                    $rd += $r
                }
                $fs.Close()
                $n++
            } catch { }
        }
        $sw.Stop()
        $sec = $sw.Elapsed.TotalSeconds
        if ($sec -lt 0.001) { $sec = 0.001 }
        Write-Host ("  第 {0} 遍（全读）: {1:N1} 秒   {2:N1} MB   {3:N1} MB/s   ({4} 个文件)" -f $pass, $sec, ($rd / 1MB), (($rd / 1MB) / $sec), $n)
    }

    Sub '顺序读吞吐（单文件连续读 64MB，排除小文件开销）'
    $big = Get-ChildItem 'C:\Windows\System32' -File -Recurse -Force -ErrorAction SilentlyContinue |
           Where-Object { $_.Length -gt 20MB } | Sort-Object Length -Descending | Select-Object -First 1
    if ($big) {
        foreach ($pass in 1, 2) {
            $sw = [System.Diagnostics.Stopwatch]::StartNew()
            $fs = [System.IO.File]::OpenRead($big.FullName)
            $buf = New-Object byte[] (1MB)
            $rd = 0
            while ($rd -lt 64MB) {
                $r = $fs.Read($buf, 0, $buf.Length)
                if ($r -le 0) { break }
                $rd += $r
            }
            $fs.Close()
            $sw.Stop()
            $sec = $sw.Elapsed.TotalSeconds
            if ($sec -lt 0.001) { $sec = 0.001 }
            Write-Host ("  第 {0} 遍: {1:N2} 秒   {2:N1} MB/s   ({3})" -f $pass, $sec, (($rd / 1MB) / $sec), $big.Name)
        }
    }

    Sub '目录枚举开销（10 万次 GetFileAttributes）'
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $c = 0
    foreach ($f in $fonts) { [void][System.IO.File]::GetAttributes($f.FullName); $c++ }
    $sw.Stop()
    Write-Host ("  {0} 次属性查询: {1:N3} 秒" -f $c, $sw.Elapsed.TotalSeconds)
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '4. 显卡与显示驱动（Intel 和 AMD 两套驱动都装着？）'
try {
    foreach ($v in @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue)) {
        Write-Host ("  适配器: {0}" -f $v.Name)
        Write-Host ("      驱动版本 {0}  日期 {1}  状态 {2}" -f $v.DriverVersion, $v.DriverDate, $v.Status)
        Write-Host ("      显存 {0:N0} MB  分辨率 {1} x {2}  刷新 {3}" -f ($v.AdapterRAM / 1MB), $v.CurrentHorizontalResolution, $v.CurrentVerticalResolution, $v.CurrentRefreshRate)
    }
    Sub '显示类设备（含隐藏/问题设备）'
    foreach ($d in @(Get-PnpDevice -Class Display -ErrorAction SilentlyContinue)) {
        Write-Host ("    {0,-46} {1,-10} {2}" -f $d.FriendlyName, $d.Status, $d.InstanceId)
    }
    Sub '所有有问题的设备（黄色感叹号）'
    $bad = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.Status -ne 'OK' })
    Write-Host ("  非 OK 状态设备 {0} 个" -f $bad.Count)
    foreach ($d in $bad) { Write-Host ("    {0,-46} {1,-12} {2}" -f $d.FriendlyName, $d.Status, $d.Class) }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '5. 磁盘错误事件全历史（7 坏块 / 9 重置 / 11 控制器错误 / 15 / 51 分页错误 / 129 复位 / 153 IO 重试）'
try {
    $ids = 7,9,11,15,51,129,153,157
    $ev = @(Get-WinEvent -LogName System -MaxEvents 4000 -ErrorAction SilentlyContinue |
            Where-Object { $_.Id -in $ids } | Sort-Object TimeCreated -Descending)
    Write-Host ("  System 日志里命中 {0} 条" -f $ev.Count)
    $ev | Group-Object Id | Sort-Object { [int]$_.Name } | ForEach-Object { Write-Host ("    ID {0,-5} {1,5} 条" -f $_.Name, $_.Count) }
    Write-Host ''
    foreach ($e in ($ev | Select-Object -First 25)) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 110) { $m = $m.Substring(0, 110) }
        Write-Host ("    [{0,-4}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '6. SSD 寿命 / 可靠性计数器'
try {
    foreach ($d in @(Get-PhysicalDisk -ErrorAction SilentlyContinue)) {
        Write-Host ("  {0}  {1}  {2}  {3:N0} GB  健康={4}" -f $d.DeviceId, $d.FriendlyName, $d.MediaType, ($d.Size / 1GB), $d.HealthStatus)
        $r = $d | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue
        if ($r) {
            foreach ($p in $r.PSObject.Properties) {
                if ($p.Name -like 'PS*') { continue }
                Write-Host ("      {0,-30} = {1}" -f $p.Name, $p.Value)
            }
        }
    }
    Sub '分区剩余空间'
    foreach ($v in @(Get-Volume -ErrorAction SilentlyContinue | Where-Object { $_.DriveLetter })) {
        Write-Host ("    {0}:  {1,-14} 剩 {2,8:N1} GB / 共 {3,8:N1} GB   文件系统 {4}" -f $v.DriveLetter, $v.FileSystemLabel, ($v.SizeRemaining / 1GB), ($v.Size / 1GB), $v.FileSystem)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '7. 4688 实况：+12s 和 +91s 那两组进程到底是谁'
try {
    $wa = $boot.AddSeconds(5)
    $wb = $boot.AddSeconds(130)
    $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Security'; Id = 4688; StartTime = $wa; EndTime = $wb } -MaxEvents 400 -ErrorAction SilentlyContinue | Sort-Object TimeCreated)
    Write-Host ("  窗口内 4688 共 {0} 条" -f $ev.Count)
    Write-Host ''
    Write-Host ('  {0,-9}{1,-8}{2,-26}{3,-46}' -f '距开机', '间隔', '新进程', '创建者')
    Write-Host ('  ' + ('-' * 92))
    $prev = $null
    foreach ($e in $ev) {
        $x = [xml]$e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = [string]$n.'#text' }
        $np = ''
        foreach ($k in @('NewProcessName','ProcessName')) { if ($d.ContainsKey($k) -and $d[$k]) { $np = $d[$k]; break } }
        $par = ''
        foreach ($k in @('ParentProcessName','CreatorProcessName')) { if ($d.ContainsKey($k) -and $d[$k]) { $par = $d[$k]; break } }
        $gap = ''; $star = ' '
        if ($prev) {
            $g = ($e.TimeCreated - $prev).TotalSeconds
            if ($g -ge 2) { $star = '★'; $gap = ('+{0:N1}s' -f $g) }
        }
        $prev = $e.TimeCreated
        $off = ($e.TimeCreated - $boot).TotalSeconds
        if ($np.Length -gt 24) { $np = $np.Substring(0, 24) }
        if ($par.Length -gt 44) { $par = $par.Substring(0, 44) }
        Write-Host ('  {0}{1,-9}{2,-8}{3,-26}{4,-46}' -f $star, ('+{0:N1}s' -f $off), $gap, $np, $par)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head '8. 已注册的 WMI Autologger 会话（谁在开机时狂写日志）'
try {
    $root = 'HKLM:\SYSTEM\CurrentControlSet\Control\WMI\Autologger'
    foreach ($k in @(Get-ChildItem $root -ErrorAction SilentlyContinue)) {
        $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        $en = $p.Start
        $f = $p.FileName
        Write-Host ("    {0,-42} Start={1,-4} 文件={2}" -f $k.PSChildName, $en, $f)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- FONTS-DONE -----'
