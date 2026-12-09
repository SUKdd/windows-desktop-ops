# =====================================================================
#  第八轮：抓"是哪个驱动初始化花了 80 秒"
#
#  铁证：
#    电源报告 Detailed OS State Data
#      DriverInitDuration = 80631 ms (混合关机恢复) / 80249 ms (睡眠恢复)
#      BiosInitDuration   = 3895 / 4074     ← 固件没问题
#      HiberReadDuration  = 4280 / 5462     ← 磁盘没问题
#      WakeDuration       = 81226 / 80879
#    开机路径 Session1InitDuration = 78525 ms  ← 同一个 80 秒
#
#  关键机会：恢复窗口里事件日志服务是活的，所以那个窗口的日志能说话
#  （开机窗口是盲区，日志服务还没起来）。
#
#  这一轮：
#    A. 全日志枚举 + 时间线：09-12 09:17:40 ~ 09:18:40（混合关机恢复）
#    B. 同样查 09-11 23:12:20 ~ 23:13:20（睡眠恢复）
#    C. setupapi.dev.log（驱动安装日志，带时间戳）
#    D. 显卡驱动服务与 DriverStore
#    E. Diagnostics-Performance 里"驱动/服务慢"的事件（102/103/109）全历史
#    F. powercfg /energy（能直接点名有问题的设备/驱动）
#    G. 恢复窗口内的 4688
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

function Timeline($wa, $wb, $label) {
    Head $label
    Write-Host ("  窗口 {0} ~ {1}" -f $wa.ToString('yyyy-MM-dd HH:mm:ss'), $wb.ToString('yyyy-MM-dd HH:mm:ss'))
    $all = @(Get-WinEvent -ListLog * -ErrorAction SilentlyContinue |
             Where-Object { $_.IsEnabled -and $_.RecordCount -gt 0 } | Sort-Object LogName)
    Write-Host ("  已启用且有记录的日志 {0} 个，逐个查..." -f $all.Count)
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
    if (-not $flat.Count) { return }
    Write-Host ''
    Write-Host ('  {0,-9}{1,-8}{2,-7}{3,-28}{4}' -f '时刻', '间隔', 'ID', '来源', '摘要')
    Write-Host ('  ' + ('-' * 126))
    $prev = $null
    foreach ($e in ($flat | Sort-Object TimeCreated)) {
        $gap = ''; $star = ' '
        if ($prev) {
            $g = ($e.TimeCreated - $prev).TotalSeconds
            if ($g -ge 2) { $star = '★'; $gap = ('+{0:N1}s' -f $g) }
        }
        $prev = $e.TimeCreated
        $src = ($e.ProviderName -replace 'Microsoft-Windows-', '')
        if ($src.Length -gt 26) { $src = $src.Substring(0, 26) }
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 56) { $m = $m.Substring(0, 56) }
        Write-Host ('  {0}{1,-9}{2,-8}{3,-7}{4,-28}{5}' -f $star, $e.TimeCreated.ToString('HH:mm:ss'), $gap, $e.Id, $src, $m)
    }
}

# ---------------------------------------------------------------- A / B
Timeline (Get-Date '2026-09-12 09:17:40') (Get-Date '2026-09-12 09:18:40') 'A. 混合关机恢复窗口（09-12 09:17:40 ~ 09:18:40）'
Timeline (Get-Date '2026-09-11 23:12:20') (Get-Date '2026-09-11 23:13:20') 'B. 睡眠恢复窗口（09-11 23:12:20 ~ 23:13:20）'

# ---------------------------------------------------------------- C
Head 'C. setupapi.dev.log（驱动安装日志，带时间戳）'
try {
    foreach ($f in @('C:\Windows\INF\setupapi.dev.log','C:\Windows\INF\setupapi.app.log','C:\Windows\INF\setupapi.offline.log')) {
        if (Test-Path $f) {
            $i = Get-Item $f
            Write-Host ("  {0,-46} {1,10:N0} B  最后写入 {2}" -f $f, $i.Length, $i.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
        } else { Write-Host ("  {0,-46} (不存在)" -f $f) }
    }
    Sub 'setupapi.dev.log 里最近与"设备启动/驱动加载"有关的 30 行'
    $p = 'C:\Windows\INF\setupapi.dev.log'
    if (Test-Path $p) {
        $lines = @(Get-Content $p -Tail 400 -ErrorAction SilentlyContinue)
        $hit = @($lines | Where-Object { $_ -match '>>> |<<< |Device Install|Driver Install|Section start|dvi:|cmd: ' })
        foreach ($l in ($hit | Select-Object -Last 30)) { Write-Host ("    {0}" -f $l.TrimEnd()) }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# ---------------------------------------------------------------- D
Head 'D. 显卡驱动服务与 DriverStore'
try {
    foreach ($s in @('amdkmdag','amdkmdap','atikmdag','atikmpag','igfx','igfxcui','igdkmd64','DXGKrnl','monitor','BasicDisplay','BasicRender','UCPD','MsSecCore','WdFilter','storahci','storport','disk','volmgr','partmgr')) {
        $k = "HKLM:\SYSTEM\CurrentControlSet\Services\$s"
        if (Test-Path $k) {
            $p = Get-ItemProperty $k -ErrorAction SilentlyContinue
            $ip = [string]$p.ImagePath
            if ($ip.Length -gt 56) { $ip = $ip.Substring(0, 56) }
            Write-Host ("    {0,-14} Start={1,-3} Type={2,-3} {3}" -f $s, $p.Start, $p.Type, $ip)
        }
    }
    Sub 'DriverStore 里显卡相关的包'
    foreach ($d in @(Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -ErrorAction SilentlyContinue |
                     Where-Object { $_.Name -match 'ati|amd|igdlh|igfx|display|monitor|basicdisplay|basicrender|netath|rt6' })) {
        Write-Host ("    {0,-62} {1}" -f $d.Name, $d.LastWriteTime.ToString('yyyy-MM-dd'))
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# ---------------------------------------------------------------- E
Head 'E. Diagnostics-Performance 里"驱动/服务/设备慢"的事件（102/103/109）全历史'
try {
    $log = 'Microsoft-Windows-Diagnostics-Performance/Operational'
    $ev = @(Get-WinEvent -LogName $log -MaxEvents 400 -ErrorAction SilentlyContinue |
            Where-Object { $_.Id -in 102,103,105,107,109 } | Sort-Object TimeCreated -Descending)
    Write-Host ("  命中 {0} 条" -f $ev.Count)
    $ev | Group-Object Id | Sort-Object { [int]$_.Name } | ForEach-Object { Write-Host ("    ID {0,-5} {1,4} 条" -f $_.Name, $_.Count) }
    Write-Host ''
    foreach ($e in ($ev | Select-Object -First 30)) {
        $x = [xml]$e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = [string]$n.'#text' }
        $name = ''
        foreach ($k in @('Name','FriendlyName','FileName','ServiceName','DeviceName','DriverName','Component')) {
            if ($d.ContainsKey($k) -and $d[$k]) { $name = $d[$k]; break }
        }
        $tot = ''; $deg = ''
        foreach ($k in @('TotalTime','Duration','TotalTimeMs')) { if ($d.ContainsKey($k)) { $tot = $d[$k]; break } }
        foreach ($k in @('DegradationTime','Degradation')) { if ($d.ContainsKey($k)) { $deg = $d[$k]; break } }
        Write-Host ("    [{0,-4}] {1}  {2,-40} 耗时={3,-10} 退化={4}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $name, $tot, $deg)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# ---------------------------------------------------------------- F
Head 'F. powercfg /energy（能点名有问题的设备/驱动）'
try {
    $outDir = 'C:\更新改造\win10-tune\_reports'
    if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
    $f = Join-Path $outDir 'energy.xml'
    if (Test-Path $f) { Remove-Item $f -Force }
    Write-Host '  正在采集 60 秒（这期间别动电源）...'
    $o = & powercfg.exe /energy /duration 60 /output $f /xml 2>&1 | Out-String
    Write-Host ("  输出: {0}" -f ($o.Trim() -replace "`r`n", ' '))
    if (Test-Path $f) { Write-Host ("  已生成: {0:N0} B" -f (Get-Item $f).Length) } else { Write-Host '  未生成文件' }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# ---------------------------------------------------------------- G
Head 'G. 恢复窗口内的 4688（谁在恢复时启动）'
try {
    foreach ($pair in @(@('2026-09-12 09:17:40','2026-09-12 09:18:40'), @('2026-09-11 23:12:20','2026-09-11 23:13:20'))) {
        $wa = Get-Date $pair[0]; $wb = Get-Date $pair[1]
        $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Security'; Id = 4688; StartTime = $wa; EndTime = $wb } -MaxEvents 400 -ErrorAction SilentlyContinue | Sort-Object TimeCreated)
        Write-Host ''
        Write-Host ("  {0} ~ {1} : 4688 共 {2} 条" -f $pair[0], $pair[1], $ev.Count)
        $prev = $null
        foreach ($e in $ev) {
            $x = [xml]$e.ToXml()
            $d = @{}
            foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = [string]$n.'#text' }
            $np = ''
            foreach ($k in @('NewProcessName','ProcessName')) { if ($d.ContainsKey($k) -and $d[$k]) { $np = $d[$k]; break } }
            $gap = ''; $star = ' '
            if ($prev) { $g = ($e.TimeCreated - $prev).TotalSeconds; if ($g -ge 2) { $star = '★'; $gap = ('+{0:N1}s' -f $g) } }
            $prev = $e.TimeCreated
            Write-Host ('    {0}{1,-9}{2,-8}{3}' -f $star, $e.TimeCreated.ToString('HH:mm:ss'), $gap, $np)
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- DRIVERHUNT-DONE -----'
