# =====================================================================
#  第六轮：
#    A. 修正上一轮的路径 bug，重查"引导驱动文件是否真的缺失"
#    B. 配置单元（hive）文件大小 —— 开机时 smss 要加载它们
#    C. 注册表规模（设备树/服务/Control 膨胀）
#    D. GraphicsDrivers —— win32k 会话初始化要读的东西
#       （ScaleFactors 膨胀是"会话初始化变慢"的已知原因，且天然确定性）
#    E. Memory Management / Executive / I/O System / SubSystems 全值
#    F. AppCompatCache(ShimCache) 大小
#    G. 显示器/显卡类幽灵项
#
#  上一轮的教训：路径拼接必须先判断 \SystemRoot 前缀，再决定要不要 Join-Path。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

# 正确的驱动路径解析
function Resolve-DrvPath($img) {
    if (-not $img) { return $null }
    $p = [string]$img
    $p = $p.Trim('"')
    if ($p -match '^\\SystemRoot')      { $p = $p -replace '^\\SystemRoot', $env:SystemRoot }
    elseif ($p -match '^\\\?\?\\')      { $p = $p -replace '^\\\?\?\\', '' }
    elseif ($p -match '^\\')            { $p = $p.TrimStart('\') }
    elseif ($p -notmatch '^[A-Za-z]:')  { $p = Join-Path $env:SystemRoot $p }
    return $p
}

# 用 reg.exe 数子键（比 PowerShell 递归快得多）
function Count-RegKeys($path) {
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $out = & reg.exe query $path /s 2>$null
    $n = 0
    foreach ($l in $out) { if ($l -match '^HKEY') { $n++ } }
    $sw.Stop()
    return @{ Count = $n; Sec = $sw.Elapsed.TotalSeconds }
}

# =====================================================================
Head 'A. 修正后重查：引导/系统驱动（Start<=1）与文件系统过滤驱动，文件真的缺失吗'
try {
    $bad = @()
    foreach ($k in @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue)) {
        $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        if (-not $p) { continue }
        $img = [string]$p.ImagePath
        if (-not $img) { continue }
        if ($img -notmatch '\.sys') { continue }
        $path = Resolve-DrvPath $img
        if (-not $path) { continue }
        if (-not (Test-Path $path)) {
            $bad += [PSCustomObject]@{ Name = $k.PSChildName; Start = $p.Start; Img = $img; Path = $path }
        }
    }
    Write-Host ("  遍历完所有服务项，ImagePath 指向 .sys 但文件不存在的: {0} 个" -f $bad.Count)
    if ($bad.Count) {
        Write-Host ''
        Write-Host ('  {0,-30}{1,-6}{2}' -f '服务名', 'Start', '解析后的路径')
        Write-Host ('  ' + ('-' * 104))
        foreach ($b in ($bad | Sort-Object Start, Name)) {
            Write-Host ('  {0,-30}{1,-6}{2}' -f $b.Name, $b.Start, $b.Path)
        }
        Write-Host ''
        Write-Host '  ★ Start=0/1 且文件真的不存在 → 内核要等固定超时，是确定性卡顿的经典原因' -ForegroundColor Red
    } else {
        Write-Host '  => 没有缺失的驱动文件。上一轮的"10 个缺失"确认是我路径拼接的假阳性。'
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'B. 配置单元（hive）文件大小 —— smss 开机时要加载它们'
try {
    $files = @(
        'C:\Windows\System32\config\SYSTEM',
        'C:\Windows\System32\config\SOFTWARE',
        'C:\Windows\System32\config\SAM',
        'C:\Windows\System32\config\SECURITY',
        'C:\Windows\System32\config\DEFAULT',
        'C:\Windows\System32\config\COMPONENTS',
        'C:\Windows\System32\config\BDR',
        'C:\Windows\System32\config\DRIVERS',
        'C:\Windows\System32\config\ELAM',
        'C:\Users\SKDD\NTUSER.DAT',
        'C:\Users\SKDD\AppData\Local\Microsoft\Windows\UsrClass.dat'
    )
    $tot = 0
    foreach ($f in $files) {
        if (Test-Path $f) {
            $i = Get-Item $f -Force
            $tot += $i.Length
            $mb = $i.Length / 1MB
            $tag = ''
            if ($mb -gt 60) { $tag = '   <<< 偏大' }
            Write-Host ("    {0,-58} {1,9:N2} MB  {2}{3}" -f ($f -replace '^C:\\Windows\\System32\\config\\','[config] '), $mb, $i.LastWriteTime.ToString('yyyy-MM-dd HH:mm'), $tag)
        } else {
            Write-Host ("    {0,-58} (不存在)" -f $f)
        }
    }
    Write-Host ("    {0,-58} {1,9:N2} MB" -f '合计', ($tot / 1MB))
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'C. 注册表规模（设备树/服务/Control 有没有膨胀）'
try {
    foreach ($p in @(
        'HKLM\SYSTEM\CurrentControlSet\Enum',
        'HKLM\SYSTEM\CurrentControlSet\Services',
        'HKLM\SYSTEM\CurrentControlSet\Control',
        'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion',
        'HKLM\SOFTWARE\WOW6432Node',
        'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion'
    )) {
        $r = Count-RegKeys $p
        Write-Host ("    {0,-58} {1,8} 个子键   ({2:N1} 秒)" -f $p, $r.Count, $r.Sec)
    }
    Sub 'Enum 设备树：present vs 幽灵'
    $enumOut = & reg.exe query 'HKLM\SYSTEM\CurrentControlSet\Enum' /s 2>$null
    Write-Host ("    Enum 下子键总数 {0}" -f @($enumOut | Where-Object { $_ -match '^HKEY' }).Count)
    Write-Host ("    present 设备数   {0}" -f @(Get-PnpDevice -PresentOnly).Count)
    Write-Host ("    全部设备数       {0}" -f @(Get-PnpDevice).Count)
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'D. GraphicsDrivers —— win32k 会话初始化要读的东西'
try {
    $gd = 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
    Sub '本键的值'
    $p = Get-ItemProperty $gd -ErrorAction SilentlyContinue
    foreach ($n in $p.PSObject.Properties) {
        if ($n.Name -like 'PS*') { continue }
        $v = [string]$n.Value
        if ($v.Length -gt 70) { $v = $v.Substring(0, 70) + '...' }
        Write-Host ("    {0,-36} = {1}" -f $n.Name, $v)
    }
    Sub '子键规模（ScaleFactors 膨胀是会话初始化变慢的已知原因）'
    foreach ($sk in @('ScaleFactors','Configuration','Connectivity','MonitorDataStore','Scheduler','Display','Video','Rotation')) {
        $full = "$gd\$sk"
        if (-not (Test-Path $full)) { continue }
        $r = Count-RegKeys ("HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\" + $sk)
        $tag = ''
        if ($sk -eq 'ScaleFactors' -and $r.Count -gt 200) { $tag = '   <<<< 膨胀！' }
        Write-Host ("    {0,-20} {1,7} 个子键   ({2:N1} 秒){3}" -f $sk, $r.Count, $r.Sec, $tag)
    }
    Sub 'GraphicsDrivers 全部子键'
    foreach ($k in @(Get-ChildItem $gd -ErrorAction SilentlyContinue)) { Write-Host ("    {0}" -f $k.PSChildName) }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'E. Session Manager 关键子键全值'
try {
    $sm = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
    foreach ($sub in @('Memory Management','Executive','I/O System','SubSystems','kernel','Configuration Manager','Power','NamespaceSeparation')) {
        $full = "$sm\$sub"
        Write-Host ''
        Write-Host ("  [{0}]" -f $sub)
        if (-not (Test-Path $full)) { Write-Host '      (不存在)'; continue }
        $p = Get-ItemProperty $full -ErrorAction SilentlyContinue
        $any = $false
        foreach ($n in $p.PSObject.Properties) {
            if ($n.Name -like 'PS*') { continue }
            $any = $true
            $v = $n.Value
            if ($v -is [array]) { $v = ($v | Select-Object -First 4) -join ' | ' }
            $s = [string]$v
            if ($s.Length -gt 88) { $s = $s.Substring(0, 88) + '...' }
            Write-Host ("      {0,-36} = {1}" -f $n.Name, $s)
        }
        if (-not $any) { Write-Host '      (本键没有值)' }
        foreach ($k in @(Get-ChildItem $full -ErrorAction SilentlyContinue)) {
            Write-Host ("      <子键> {0}" -f $k.PSChildName)
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'F. AppCompatCache(ShimCache) / 兼容性缓存大小'
try {
    foreach ($rk in @(
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\AppCompatCache',
        'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\AppCompatFlags'
    )) {
        Write-Host ("  {0}" -f $rk)
        $p = Get-ItemProperty $rk -ErrorAction SilentlyContinue
        if (-not $p) { Write-Host '      (无)'; continue }
        foreach ($n in $p.PSObject.Properties) {
            if ($n.Name -like 'PS*') { continue }
            $v = $n.Value
            $len = 0
            if ($v -is [byte[]]) { $len = $v.Length }
            elseif ($v -is [array]) { $len = $v.Count }
            else { $len = ([string]$v).Length }
            Write-Host ("      {0,-30} 类型={1,-18} 长度={2}" -f $n.Name, $v.GetType().Name, $len)
        }
        foreach ($k in @(Get-ChildItem $rk -ErrorAction SilentlyContinue)) {
            Write-Host ("      <子键> {0}" -f $k.PSChildName)
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'G. 显示器 / 显卡 类设备的幽灵项'
try {
    foreach ($cls in @('DISPLAY','Monitor')) {
        $root = "HKLM:\SYSTEM\CurrentControlSet\Enum\$cls"
        if (-not (Test-Path $root)) { Write-Host ("  {0} : (不存在)" -f $cls); continue }
        $n = @(Get-ChildItem $root -Recurse -ErrorAction SilentlyContinue).Count
        Write-Host ("  Enum\{0} 下子键 {1} 个" -f $cls, $n)
    }
    Sub 'Monitors 类（{4d36e96e-e325-11ce-bfc1-08002be10318}）'
    foreach ($k in @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e96e-e325-11ce-bfc1-08002be10318}' -ErrorAction SilentlyContinue)) {
        $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
        if ($p.DriverDesc -or $p.MatchingDeviceId) {
            Write-Host ("    {0,-40} {1}" -f $k.PSChildName, $p.DriverDesc)
        }
    }
    Sub '当前实际连接的显示器 / 分辨率'
    foreach ($m in @(Get-CimInstance Win32_DesktopMonitor -ErrorAction SilentlyContinue)) {
        Write-Host ("    {0,-46} {1}x{2}" -f $m.Name, $m.ScreenWidth, $m.ScreenHeight)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- REGBLOAT-DONE -----'
