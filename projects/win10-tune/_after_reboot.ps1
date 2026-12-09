# =====================================================================
#  重启后复验（只读，不改任何东西）
#    1. 这次开机耗时 vs 改前 174.7 秒
#    2. 14 项优化改动重启后是否依然生效
#    3. 两个老毛病（7026 dam / 7000 ShareMouse）是否消失
#    4. 网心云电脑宝是否还是干净的
#    5. 当前负载
# =====================================================================
$ErrorActionPreference = 'Continue'
function Head($t) { Write-Host ''; Write-Host ('=' * 70); Write-Host "  $t"; Write-Host ('=' * 70) }
function Sub($t)  { Write-Host ''; Write-Host "  --- $t ---" }

# ---------------------------------------------------------------- 1
Head '1. 开机耗时（Microsoft-Windows-Diagnostics-Performance 事件 100）'

$log = 'Microsoft-Windows-Diagnostics-Performance/Operational'
$ev = @(Get-WinEvent -LogName $log -MaxEvents 800 -ErrorAction SilentlyContinue)
$boots = @($ev | Where-Object { $_.Id -eq 100 } | Select-Object -First 4)

Write-Host ("  日志内共 {0} 条事件，找到 {1} 次开机记录" -f $ev.Count, $boots.Count)

$key = @('BootTime','BootSmssInitTime','Session1InitDuration','OSLoaderDuration',
         'BootKernelInitTime','BootExplorerInitTime','BootPostBootTime','BootMainPathBootTime',
         'BootUserProfileProcessingTime','BootPnPInitStartTimeMSec')
$label = @{
    'BootTime'                     = '总开机'
    'BootSmssInitTime'             = 'Smss会话'
    'Session1InitDuration'         = '会话1'
    'OSLoaderDuration'             = '加载系统'
    'BootKernelInitTime'           = '内核'
    'BootExplorerInitTime'         = '起桌面'
    'BootPostBootTime'             = '登录后'
    'BootMainPathBootTime'         = '主路径'
    'BootUserProfileProcessingTime'= '用户配置'
    'BootPnPInitStartTimeMSec'     = 'PnP起点'
}

$rows = @()
foreach ($b in $boots) {
    $x = [xml]$b.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    $rows += [PSCustomObject]@{ Time = $b.TimeCreated; Data = $d }
}

# 表头
$hdr = '  {0,-20}' -f '开机时刻'
foreach ($k in $key) { $hdr += ('{0,12}' -f $label[$k]) }
Write-Host $hdr
Write-Host ('  ' + ('-' * 140))

foreach ($r in $rows) {
    $line = '  {0,-20}' -f $r.Time.ToString('MM-dd HH:mm:ss')
    foreach ($k in $key) {
        $v = 0.0
        if ($r.Data.ContainsKey($k)) { [void][double]::TryParse($r.Data[$k], [ref]$v) }
        if ($v -ge 1000) { $line += ('{0,12:N1}' -f ($v / 1000)) } else { $line += ('{0,12:N0}' -f $v) }
    }
    Write-Host $line
}
Write-Host '  （单位：BootTime/Smss/Session1/OSLoader/... 大数字为"秒"，小于 1000 的为"毫秒"）'

if ($rows.Count -ge 2) {
    $now = 0.0; $old = 0.0
    [void][double]::TryParse($rows[0].Data['BootTime'], [ref]$now)
    [void][double]::TryParse($rows[1].Data['BootTime'], [ref]$old)
    Write-Host ''
    Write-Host ("  本次开机 BootTime = {0:N1} 秒" -f ($now / 1000))
    Write-Host ("  上次开机 BootTime = {0:N1} 秒" -f ($old / 1000))
    Write-Host ("  变化 = {0:+#,##0.0;-#,##0.0;0.0} 秒" -f (($now - $old) / 1000))
}

# 逐阶段对比最近两次
if ($rows.Count -ge 2) {
    Sub '逐阶段对比（本次 vs 上次，秒）'
    Write-Host ('  {0,-34}{1,12}{2,12}{3,12}' -f '阶段', '本次', '上次', '差值')
    Write-Host ('  ' + ('-' * 70))
    foreach ($k in @('BootTime','BootSmssInitTime','Session1InitDuration','OSLoaderDuration',
                     'BootExplorerInitTime','BootPostBootTime','BootMainPathBootTime')) {
        $a = 0.0; $b = 0.0
        [void][double]::TryParse($rows[0].Data[$k], [ref]$a)
        [void][double]::TryParse($rows[1].Data[$k], [ref]$b)
        if ($a -eq 0 -and $b -eq 0) { continue }
        Write-Host ('  {0,-34}{1,12:N1}{2,12:N1}{3,12:+#,##0.0;-#,##0.0;0.0}' -f $k, ($a/1000), ($b/1000), (($a-$b)/1000))
    }
}

# ---------------------------------------------------------------- 2
Head '2. 优化改动重启后是否依然生效'

Sub '2a. 服务 / 驱动启动类型（注册表 Start：2=自动 3=手动 4=禁用）'
$want = @{
    'ShareMouse Service' = 4
    'SysMain'            = 4
    'WSearch'            = 4
    'DiagTrack'          = 4
    'MapsBroker'         = 4
    'edgeupdate'         = 4
    'UsoSvc'             = 3
    'dam'                = 4
}
$startMap = @{ 0='Boot'; 1='System'; 2='自动'; 3='手动'; 4='禁用' }
foreach ($n in ($want.Keys | Sort-Object)) {
    $p = "HKLM:\SYSTEM\CurrentControlSet\Services\$n"
    if (Test-Path $p) {
        $cur = (Get-ItemProperty $p -Name Start -ErrorAction SilentlyContinue).Start
        $ok = ($cur -eq $want[$n])
        $tag = if ($ok) { 'OK' } else { '不符 !!' }
        Write-Host ("  {0,-22} Start={1} ({2})   期望={3} ({4})   {5}" -f `
            $n, $cur, $startMap[[int]$cur], $want[$n], $startMap[$want[$n]], $tag) `
            -ForegroundColor $(if ($ok) { 'Green' } else { 'Red' })
    } else {
        Write-Host ("  {0,-22} 服务不存在" -f $n) -ForegroundColor Yellow
    }
}

Sub '2b. 开机自启项（StartupApproved：首字节 3 = 已禁用）'
foreach ($pair in @(@('HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run','HKCU\Run'),
                    @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run','HKLM\Run'),
                    @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32','HKLM\Run32'))) {
    $k = $pair[0]
    if (-not (Test-Path $k)) { continue }
    Write-Host ("  [{0}]" -f $pair[1]) -ForegroundColor Cyan
    $props = Get-ItemProperty $k -ErrorAction SilentlyContinue
    if (-not $props) { Write-Host '    (空)'; continue }
    foreach ($pn in ($props.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' }).Name) {
        $val = $props.$pn
        $state = '启用'
        if ($val -is [byte[]] -and $val.Length -ge 1 -and $val[0] -eq 3) { $state = '已禁用' }
        Write-Host ("    {0,-46} {1}" -f $pn, $state) -ForegroundColor $(if ($state -eq '已禁用') { 'Green' } else { 'Gray' })
    }
}

# ---------------------------------------------------------------- 3
Head '3. 老毛病是否消失（开机后的事件）'
$since = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Host ("  本次开机时刻: {0}" -f $since)

$bad = @(Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -ErrorAction SilentlyContinue |
         Where-Object { $_.Id -in 7000,7009,7011,7022,7026,7031,7034,7043 })
if ($bad.Count -eq 0) {
    Write-Host '  开机后没有任何服务/驱动启动失败事件 —— 两个老毛病都没了。' -ForegroundColor Green
} else {
    Write-Host ("  开机后有 {0} 条失败事件：" -f $bad.Count) -ForegroundColor Yellow
    foreach ($e in $bad) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 120) { $m = $m.Substring(0, 120) }
        Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('HH:mm:ss'), $m)
    }
}

Sub '开机后服务启动类型被改动的事件（7040）'
$e7040 = @(Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -ErrorAction SilentlyContinue |
           Where-Object { $_.Id -eq 7040 })
if ($e7040.Count -eq 0) { Write-Host '  无（说明没人再改服务启动类型）' }
else { foreach ($e in $e7040) { Write-Host ("    {0}  {1}" -f $e.TimeCreated.ToString('HH:mm:ss'), ($e.Message -replace "`r`n",' ')) } }

# ---------------------------------------------------------------- 4
Head '4. 网心云电脑宝是否还是干净的'
$appDir = 'C:\Program Files\OneThingPcLite'
$checks = [ordered]@{
    '安装目录'          = (Test-Path $appDir)
    '服务 oc-supervisord' = [bool](Get-Service -Name 'oc-supervisord' -ErrorAction SilentlyContinue)
    '服务注册表键'      = (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\oc-supervisord')
    'HKLM\SOFTWARE\OneThingPcLite' = (Test-Path 'HKLM:\SOFTWARE\OneThingPcLite')
    'Run 自启项'        = [bool](Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run' -Name 'OneThingPcLite' -ErrorAction SilentlyContinue)
    'AppData 目录'      = (Test-Path (Join-Path $env:APPDATA 'onething_pc_lite'))
}
foreach ($k in $checks.Keys) {
    $bad = $checks[$k]
    Write-Host ("  {0,-34} {1}" -f $k, $(if ($bad) { '又出现了 !!' } else { '干净 OK' })) `
        -ForegroundColor $(if ($bad) { 'Red' } else { 'Green' })
}
$p = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -like "$appDir*" })
Write-Host ("  {0,-34} {1}" -f '相关进程', $(if ($p.Count) { "$($p.Count) 个 !!" } else { '0 个 OK' })) `
    -ForegroundColor $(if ($p.Count) { 'Red' } else { 'Green' })

# ---------------------------------------------------------------- 5
Head '5. 当前负载'
$os = Get-CimInstance Win32_OperatingSystem
$freeMB = [int]($os.FreePhysicalMemory / 1KB)
$totMB  = [int]($os.TotalVisibleMemorySize / 1KB)
$cpu = (Get-CimInstance Win32_Processor | Measure-Object -Property LoadPercentage -Average).Average
Write-Host ("  开机已 {0:N0} 秒（约 {1:N1} 小时）" -f ((Get-Date) - $since).TotalSeconds, ((Get-Date) - $since).TotalHours)
Write-Host ("  进程总数      : {0}" -f @(Get-Process).Count)
Write-Host ("  CPU 当前负载  : {0} %" -f $cpu)
Write-Host ("  可用内存      : {0:N2} GB / 共 {1:N2} GB" -f ($freeMB/1024), ($totMB/1024))

Sub '累计 CPU 前 8'
Get-Process -ErrorAction SilentlyContinue | Sort-Object CPU -Descending | Select-Object -First 8 |
    ForEach-Object { Write-Host ("    {0,-28} {1,10:N1} 秒   {2,6} MB" -f $_.ProcessName, $_.CPU, [int]($_.WorkingSet64/1MB)) }

Write-Host ''
Write-Host '----- AFTER-REBOOT-DONE -----'
