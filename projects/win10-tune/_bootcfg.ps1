# =====================================================================
#  第五轮：锁定"services.exe 启动之前"的那 110 秒
#
#  已确定：
#    +12.0s csrss(session1) 创建 → +90.5s winlogon 创建   （78.5s 全系统冻结）
#    +90.8s fontdrvhost 创建   → +122.1s services/lsass 创建（31.3s 又冻结）
#    ⇒ 卡顿发生在 services.exe 之前，所以"服务"层面的东西全部无关
#    ⇒ 能参与的只有：引导期驱动(Start=0/1)、文件系统过滤驱动、内核自身配置
#
#  这一轮要查的：
#    A. Driver Verifier（驱动程序验证器）有没有被误开  ← 会让所有驱动调用变慢，且确定性
#    B. GlobalFlag / IFEO / AppVerifier（调试与堆校验开关，同样会让一切变慢）
#    C. 引导启动的驱动/服务里，有没有"文件已经不在了"的（内核要等固定超时）
#    D. 文件系统过滤驱动 / 迷你过滤驱动（卸载残留的经典重灾区）
#    E. bcdedit 引导配置（debug / onecpu / numproc / bootlog）
#    F. 内存与页面文件（会话创建要分配内存）
#    G. 那两个 Error 状态的 PCI 设备是什么
#    H. Session Manager 关键值全摊开
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

# =====================================================================
Head 'A. Driver Verifier（驱动程序验证器）—— 误开会让开机慢到分钟级'
try {
    $mm = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management'
    $lvl = (Get-ItemProperty $mm -Name VerifyDriverLevel).VerifyDriverLevel
    $drv = (Get-ItemProperty $mm -Name VerifyDrivers).VerifyDrivers
    Write-Host ("  VerifyDriverLevel = {0}   (0 或不存在 = 未开启)" -f $lvl)
    Write-Host ("  VerifyDrivers     = {0}" -f $drv)
    $vf = (Get-ItemProperty $mm -Name VerifierFlags).VerifierFlags
    Write-Host ("  VerifierFlags     = {0}" -f $vf)
    if ($lvl -or $drv) {
        Write-Host ''
        Write-Host '  ★★★ 驱动程序验证器是开着的！这就是确定性变慢的头号嫌疑 ★★★' -ForegroundColor Red
    } else {
        Write-Host '  => 未开启，排除。'
    }
    Sub 'VolatileSettings / 其它验证器位置'
    foreach ($rk in @(
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management',
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
    )) {
        $p = Get-ItemProperty $rk -ErrorAction SilentlyContinue
        foreach ($n in $p.PSObject.Properties) {
            if ($n.Name -match 'Verif|Verifier|PoolTag|PoolTracking|PoolQuota|KernelVerifier') {
                Write-Host ("    {0}\{1} = {2}" -f ($rk -replace '.*\\',''), $n.Name, $n.Value)
            }
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'B. GlobalFlag / IFEO / AppVerifier（调试、堆校验开关）'
try {
    $sm = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
    foreach ($n in @('GlobalFlag','Debug Print Filter')) {
        $v = (Get-ItemProperty $sm -Name $n -ErrorAction SilentlyContinue).$n
        if ($n -eq 'Debug Print Filter') {
            Write-Host ("  {0} : (子键)" -f $n)
            foreach ($k in @(Get-ChildItem "$sm\$n" -ErrorAction SilentlyContinue)) {
                $p = Get-ItemProperty $k.PSPath
                foreach ($x in $p.PSObject.Properties) { if ($x.Name -notlike 'PS*') { Write-Host ("      {0} = {1}" -f $x.Name, $x.Value) } }
            }
        } else {
            if ($null -eq $v) { Write-Host ("  {0} = (不存在，正常)" -f $n) }
            else { Write-Host ("  {0} = 0x{1:X}  <<< 非空就要留意" -f $n, $v) }
        }
    }
    Write-Host ("  AppVerifier 键存在 = {0}" -f (Test-Path "$sm\AppVerifier"))

    Sub 'Image File Execution Options：有 Debugger / GlobalFlag / VerifierDlls 的条目'
    $roots = @(
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Image File Execution Options',
        'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options'
    )
    $n = 0
    foreach ($r in $roots) {
        foreach ($k in @(Get-ChildItem $r -ErrorAction SilentlyContinue)) {
            $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
            if (-not $p) { continue }
            $interesting = @($p.PSObject.Properties | Where-Object { $_.Name -match 'Debugger|GlobalFlag|VerifierDlls|MitigationOptions|TracingFlags|UseFilter' })
            if ($interesting.Count) {
                $n++
                Write-Host ("    {0}" -f $k.Name)
                foreach ($x in $interesting) { Write-Host ("        {0} = {1}" -f $x.Name, $x.Value) }
            }
        }
    }
    Write-Host ("  共 {0} 个值得注意的 IFEO 条目" -f $n)
    if ($n -eq 0) { Write-Host '  => 干净，排除。' }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'C. 引导/系统启动的驱动与服务：有没有"文件已经不在了"的（内核要等固定超时）'
try {
    $svcRoot = 'HKLM:\SYSTEM\CurrentControlSet\Services'
    $boot = @()
    foreach ($k in @(Get-ChildItem $svcRoot -ErrorAction SilentlyContinue)) {
        $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        if (-not $p) { continue }
        $st = $p.Start
        if ($null -eq $st) { continue }
        if ([int]$st -le 1) {
            $ip = [string]$p.ImagePath
            $grp = [string]$p.Group
            $boot += [PSCustomObject]@{ Name = $k.PSChildName; Start = [int]$st; Type = $p.Type; Img = $ip; Group = $grp }
        }
    }
    Write-Host ("  Start<=1（引导/系统加载）的项共 {0} 个" -f $boot.Count)
    Write-Host ''
    Write-Host ('  {0,-34}{1,-6}{2,-9}{3}' -f '名称', 'Start', '文件在?', 'ImagePath')
    Write-Host ('  ' + ('-' * 110))
    $missing = 0
    foreach ($b in ($boot | Sort-Object Start, Name)) {
        $img = $b.Img
        $ok = '?'
        if ($img -match '\.sys') {
            $path = $img
            if ($path -notmatch '^[A-Za-z]:') { $path = Join-Path $env:SystemRoot $path }
            $path = $path -replace '^\\SystemRoot', $env:SystemRoot -replace '^\\\?\?\\', '' -replace '^system32', "$env:SystemRoot\system32"
            $ok = if (Test-Path $path) { '是' } else { '否!!' }
            if ($ok -ne '是') { $missing++ }
        } elseif (-not $img) { $ok = '无' }
        else { $ok = '-' }
        $im = $img; if ($im.Length -gt 62) { $im = $im.Substring(0, 62) }
        Write-Host ('  {0,-34}{1,-6}{2,-9}{3}' -f $b.Name, $b.Start, $ok, $im)
    }
    Write-Host ''
    Write-Host ("  >>> 文件缺失的引导项: {0} 个" -f $missing)
    if ($missing) { Write-Host '      ★ 这些会让内核在引导时等固定超时，是确定性卡顿的经典原因' -ForegroundColor Red }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'D. 文件系统过滤驱动 / 迷你过滤驱动（卸载残留的重灾区）'
try {
    Sub 'FSFilter 组的所有服务（含类型与文件是否存在）'
    foreach ($k in @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue)) {
        $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        if (-not $p) { continue }
        $grp = [string]$p.Group
        if ($grp -like 'FSFilter*' -or $grp -eq 'Boot Bus Extender' -or $grp -eq 'SCSI miniport' -or $grp -eq 'PnP Filter') {
            $ip = [string]$p.ImagePath
            $path = $ip
            if ($path -notmatch '^[A-Za-z]:') { $path = Join-Path $env:SystemRoot $path }
            $path = $path -replace '^\\SystemRoot', $env:SystemRoot
            $ex = if (Test-Path $path) { 'OK ' } else { '缺失!!' }
            Write-Host ("    {0,-28} Start={1,-3} {2} {3}" -f $k.PSChildName, $p.Start, $ex, $ip)
        }
    }
    Sub '已注册的迷你过滤驱动实例（Altitude 排序）'
    foreach ($k in @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue)) {
        $inst = Join-Path $k.PSPath 'Instances'
        if (Test-Path $inst) {
            $p = Get-ItemProperty $inst -ErrorAction SilentlyContinue
            if ($p.DefaultInstance) {
                Write-Host ("    {0,-28} 默认实例={1}   altitude={2}" -f $k.PSChildName, $p.DefaultInstance, $p.Altitude)
            }
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'E. bcdedit 引导配置（debug / onecpu / numproc / bootlog / hypervisor）'
try {
    $out = & bcdedit.exe /enum '{current}' 2>&1 | Out-String
    if (-not $out -or $out -match '拒绝访问|Access is denied') {
        $out = & bcdedit.exe /enum 2>&1 | Out-String
    }
    foreach ($l in ($out -split "`r`n")) { if ($l.Trim()) { Write-Host ("    {0}" -f $l.TrimEnd()) } }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'F. 内存与页面文件（会话创建要分配内存）'
try {
    $cs = Get-CimInstance Win32_ComputerSystem
    $os = Get-CimInstance Win32_OperatingSystem
    Write-Host ("  物理内存总计   {0:N0} MB" -f ($cs.TotalPhysicalMemory / 1MB))
    Write-Host ("  当前可用       {0:N0} MB" -f ($os.FreePhysicalMemory / 1KB))
    Write-Host ("  提交限制       {0:N0} MB   当前提交 {1:N0} MB" -f ($os.TotalVirtualMemorySize / 1KB), (($os.TotalVirtualMemorySize - $os.FreeVirtualMemory) / 1KB))
    Write-Host ("  内存条:")
    foreach ($m in @(Get-CimInstance Win32_PhysicalMemory -ErrorAction SilentlyContinue)) {
        Write-Host ("      {0,-22} {1,6:N0} MB  {2} MHz  {3}  {4}" -f $m.DeviceLocator, ($m.Capacity / 1MB), $m.Speed, $m.Manufacturer, $m.PartNumber)
    }
    Sub '页面文件配置'
    $pf = Get-CimInstance Win32_PageFileSetting -ErrorAction SilentlyContinue
    if ($pf) { foreach ($p in $pf) { Write-Host ("    {0}  初始 {1} MB  最大 {2} MB" -f $p.Name, $p.InitialSize, $p.MaximumSize) } }
    else { Write-Host '    未显式配置（系统托管）' }
    $pu = Get-CimInstance Win32_PageFileUsage -ErrorAction SilentlyContinue
    if ($pu) { foreach ($p in $pu) { Write-Host ("    {0}  当前 {1} MB  峰值 {2} MB  分配 {3} MB" -f $p.Name, $p.CurrentUsage, $p.PeakUsage, $p.AllocatedBaseSize) } }
    $mm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management' -ErrorAction SilentlyContinue
    foreach ($n in @('PagingFiles','ExistingPageFiles','ClearPageFileAtShutdown','LargeSystemCache','SystemPages','PagedPoolSize','NonPagedPoolSize')) {
        $v = $mm.$n
        if ($v -is [array]) { $v = $v -join ' | ' }
        Write-Host ("    {0,-28} = {1}" -f $n, $v)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'G. 两个 Error 状态的 PCI 设备到底是什么'
try {
    foreach ($d in @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Error' })) {
        Write-Host ("  设备: {0}" -f $d.FriendlyName)
        Write-Host ("      实例 {0}" -f $d.InstanceId)
        Write-Host ("      类   {0}  问题代码 {1}" -f $d.Class, $d.Problem)
        $hw = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_HardwareIds' -ErrorAction SilentlyContinue).Data
        foreach ($h in @($hw)) { Write-Host ("      HWID {0}" -f $h) }
    }
    Write-Host ''
    Write-Host '  另外：present 设备总数 / 幽灵设备数'
    Write-Host ("    present(OK+Error+Unknown 里 present 的) = {0}" -f @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue).Count)
    Write-Host ("    全部（含幽灵）                        = {0}" -f @(Get-PnpDevice -ErrorAction SilentlyContinue).Count)
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'H. Session Manager 关键值全摊开'
try {
    $sm = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
    Sub '本键下的值'
    $p = Get-ItemProperty $sm -ErrorAction SilentlyContinue
    foreach ($n in $p.PSObject.Properties) {
        if ($n.Name -like 'PS*') { continue }
        $v = $n.Value
        if ($v -is [array]) { $v = ($v | Select-Object -First 6) -join ' | ' }
        $s = [string]$v
        if ($s.Length -gt 100) { $s = $s.Substring(0, 100) + '...' }
        Write-Host ("    {0,-32} = {1}" -f $n.Name, $s)
    }
    Sub '子键'
    foreach ($k in @(Get-ChildItem $sm -ErrorAction SilentlyContinue)) { Write-Host ("    {0}" -f $k.PSChildName) }
    Sub 'DOS Devices（指向不存在的设备会卡住打开它的进程）'
    foreach ($k in @(Get-ChildItem "$sm\DOS Devices" -ErrorAction SilentlyContinue)) {
        $q = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        foreach ($n in $q.PSObject.Properties) { if ($n.Name -notlike 'PS*') { Write-Host ("    {0} -> {1}" -f $n.Name, $n.Value) } }
    }
    Sub 'SubSystems 全摊开'
    foreach ($k in @(Get-ChildItem "$sm\SubSystems" -ErrorAction SilentlyContinue)) {
        $q = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        foreach ($n in $q.PSObject.Properties) { if ($n.Name -notlike 'PS*') { Write-Host ("    {0} = {1}" -f $n.Name, $n.Value) } }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- BOOTCFG-DONE -----'
