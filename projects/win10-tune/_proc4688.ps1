# =====================================================================
#  定位那 78.5 秒到底卡在"等谁"
#    A. 进程创建事件(4688)全字段 —— 看空白前后分别创建了什么进程
#    B. Windows 自己的"慢在哪"报告（事件 101/102/103/106/109/110）
#    C. 电源状态 / 页面文件（快速启动开着但 hiberfil.sys 不存在，要查清）
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 76); Write-Host "  $t"; Write-Host ('=' * 76) }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Host ("  本次开机: {0}" -f $boot)

# ---------------------------------------------------------------- A
Head 'A. 开机后 130 秒内的"进程创建"事件（全字段）'
$ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Security'; Id = 4688; StartTime = $boot.AddSeconds(-2); EndTime = $boot.AddSeconds(130) } -MaxEvents 300 -ErrorAction SilentlyContinue)
Write-Host ("  共 {0} 条" -f $ev.Count)
Write-Host ''
Write-Host ('  {0,-8}{1,-9}{2,-7}{3,-30}{4}' -f '距开机', '新进程PID', '父PID', '新进程', '创建者')
Write-Host ('  ' + ('-' * 128))

$prev = $null
foreach ($e in ($ev | Sort-Object TimeCreated)) {
    $x = [xml]$e.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    $off = ($e.TimeCreated - $boot).TotalSeconds
    $gap = ''; $star = ' '
    if ($prev -ne $null) {
        $g = $off - $prev
        if ($g -ge 3) { $star = '★'; $gap = ('+{0:N1}s' -f $g) }
    }
    $prev = $off
    $new = [System.IO.Path]::GetFileName($d['NewProcessName'])
    if (-not $new) { $new = $d['NewProcessName'] }
    $cre = [System.IO.Path]::GetFileName($d['ParentProcessName'])
    if (-not $cre) { $cre = $d['CreatorProcessName'] }
    if (-not $cre) { $cre = $d['ParentProcessId'] }
    if ($new.Length -gt 28) { $new = $new.Substring(0, 28) }
    if ($cre.Length -gt 30) { $cre = $cre.Substring(0, 30) }
    Write-Host ('  {0}{1,-8}{2,-9}{3,-7}{4,-30}{5} {6}' -f $star, ('+{0:N1}s' -f $off), $d['NewProcessId'], $d['ProcessId'], $new, $cre, $gap)
}

# 专门把空白前后两条挑出来
Write-Host ''
Write-Host '  === 空白前后 ==='
$sorted = @($ev | Sort-Object TimeCreated)
for ($i = 1; $i -lt $sorted.Count; $i++) {
    $g = ($sorted[$i].TimeCreated - $sorted[$i-1].TimeCreated).TotalSeconds
    if ($g -ge 3) {
        $x1 = [xml]$sorted[$i-1].ToXml(); $d1 = @{}
        foreach ($n in $x1.Event.EventData.Data) { $d1[$n.Name] = $n.'#text' }
        $x2 = [xml]$sorted[$i].ToXml(); $d2 = @{}
        foreach ($n in $x2.Event.EventData.Data) { $d2[$n.Name] = $n.'#text' }
        Write-Host ("    空白前最后一条 (+{0:N1}s): {1}" -f (($sorted[$i-1].TimeCreated - $boot).TotalSeconds), $d1['NewProcessName'])
        Write-Host ("      命令行: {0}" -f $d1['CommandLine'])
        Write-Host ("    空白 {0:N1} 秒" -f $g)
        Write-Host ("    空白后第一条 (+{0:N1}s): {1}" -f (($sorted[$i].TimeCreated - $boot).TotalSeconds), $d2['NewProcessName'])
        Write-Host ("      命令行: {0}" -f $d2['CommandLine'])
    }
}

# ---------------------------------------------------------------- B
Head 'B. Windows 自己的"慢在哪"报告（Diagnostics-Performance 事件 101~110）'
$dp = @(Get-WinEvent -LogName 'Microsoft-Windows-Diagnostics-Performance/Operational' -MaxEvents 400 -ErrorAction SilentlyContinue)
$slow = @($dp | Where-Object { $_.Id -in 101,102,103,106,107,109,110,200,201,202,203,204,205 } |
          Sort-Object TimeCreated -Descending | Select-Object -First 30)
if ($slow.Count -eq 0) {
    Write-Host '  没有任何"慢XX"记录 —— Windows 认为没有单项拖后腿（说明是"等"，不是"某项算得慢"）'
} else {
    foreach ($e in $slow) {
        $x = [xml]$e.ToXml(); $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
        $name = ''; $dur = ''
        foreach ($k in $d.Keys) {
            if (-not $name -and $k -match 'Name|FriendlyName|FileName|Service|Device|Application') { $name = $d[$k] }
            if (-not $dur  -and $k -match 'Time|Duration') { $dur = $d[$k] }
        }
        Write-Host ("  [{0}] {1}  {2}  {3} ms" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $name, $dur)
    }
}
Write-Host ''
Write-Host ("  Diagnostics-Performance 日志内事件总数 = {0}" -f $dp.Count)
$byId = $dp | Group-Object Id | Sort-Object Count -Descending | Select-Object -First 12
foreach ($g in $byId) { Write-Host ("    ID {0,-5} {1} 条" -f $g.Name, $g.Count) }

# ---------------------------------------------------------------- C
Head 'C. 电源 / 快速启动 / 页面文件'
Write-Host '  powercfg /a （可用的睡眠状态）:'
$pa = & powercfg.exe /a 2>&1 | Out-String
Write-Host ("    " + ($pa.Trim() -replace "`r`n", "`r`n    "))

Write-Host ''
Write-Host '  Fast Startup 相关注册表:'
$pw = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
foreach ($n in @('HiberbootEnabled','HibernateEnabled','HibernateEnabledDefault','HiberFileSizePercent','AwayModeEnabled')) {
    Write-Host ("    {0,-26} = {1}" -f $n, $pw.$n)
}
Write-Host ("    C:\hiberfil.sys 存在 = {0}" -f (Test-Path 'C:\hiberfil.sys'))
Write-Host ("    C:\swapfile.sys 存在 = {0}" -f (Test-Path 'C:\swapfile.sys'))

Write-Host ''
Write-Host '  页面文件:'
$ps = Get-CimInstance Win32_PageFileSetting
if ($ps) { foreach ($p in $ps) { Write-Host ("    {0}  初始 {1} MB / 最大 {2} MB" -f $p.Name, $p.InitialSize, $p.MaximumSize) } }
else { Write-Host '    （没有显式设置 → 系统托管）' }
Write-Host ("    自动管理页面文件 = {0}" -f (Get-CimInstance Win32_ComputerSystem).AutomaticManagedPagefile)
$pu = Get-CimInstance Win32_PageFileUsage
foreach ($p in $pu) { Write-Host ("    {0}  已用 {1} MB / 分配 {2} MB / 峰值 {3} MB" -f $p.Name, $p.CurrentUsage, $p.AllocatedBaseSize, $p.PeakUsage) }

# ---------------------------------------------------------------- D
Head 'D. 关机/重启耗时（事件 200~203，看上次关机是不是也异常）'
$sd = @($dp | Where-Object { $_.Id -in 200,201,202,203,204,205 } | Sort-Object TimeCreated -Descending | Select-Object -First 8)
if ($sd.Count -eq 0) { Write-Host '  无记录' }
foreach ($e in $sd) {
    $x = [xml]$e.ToXml(); $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    $m = ($e.Message -replace "`r`n", ' ')
    if ($m.Length -gt 130) { $m = $m.Substring(0, 130) }
    Write-Host ("  [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
}

Write-Host ''
Write-Host '----- PROC4688-DONE -----'
