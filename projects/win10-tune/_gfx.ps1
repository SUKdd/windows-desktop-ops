# =====================================================================
#  第七轮：验证"某个设备初始化撞上固定超时"这条线索
#
#  支撑证据：
#    - 从睡眠恢复设备耗时 DeviceResumeTime = 86.2 秒
#    - 开机创建会话 1 耗时 Session1InitDuration = 78.5 秒
#    - 两条路径都必经图形栈（恢复要重新初始化显示驱动，创建会话要 win32k 初始化显示）
#    - 本机双显卡：Intel HD 3000(2016驱动) + AMD Radeon HD 7400M(2015驱动)
#    - 两个 PCI 设备驱动安装失败：Intel MEI(8086:1C3A)、Realtek 读卡器(10EC:5209)
#
#  这一轮要拿到：
#    A. 显卡与驱动详情（哪个是主显卡、驱动文件日期、INF）
#    B. TDR(显示驱动无响应) 与显示相关事件全历史
#    C. Kernel-Power 睡眠/恢复事件及耗时（对照 86 秒）
#    D. 开机窗口内图形/PnP 日志
#    E. Session Manager\Power 的关键耗时值
#    F. GDI 字体枚举实测耗时（字体假设的最后一次机会）
#    G. powercfg 电源报告（能直接点名"哪个设备慢"）
#    H. 显示类设备属性
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 78); Write-Host "  $t"; Write-Host ('=' * 78) }
function Sub($t)  { Write-Host ''; Write-Host ("  --- $t ---") }

$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime

# =====================================================================
Head 'A. 显卡与驱动详情'
try {
    foreach ($v in @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue)) {
        Write-Host ("  == {0}" -f $v.Name)
        Write-Host ("     驱动版本 {0}   驱动日期 {1}   INF {2}" -f $v.DriverVersion, $v.DriverDate, $v.InfFilename)
        Write-Host ("     状态 {0}   当前分辨率 {1}x{2} @ {3}Hz" -f $v.Status, $v.CurrentHorizontalResolution, $v.CurrentVerticalResolution, $v.CurrentRefreshRate)
        Write-Host ("     PNPDeviceID {0}" -f $v.PNPDeviceID)
        Write-Host ("     可用性 {0}  配置管理器错误码 {1}" -f $v.Availability, $v.ConfigManagerErrorCode)
    }
    Sub '驱动 .sys 文件与日期'
    foreach ($f in @('atikmdag.sys','atikmpag.sys','igdkmd64.sys','igdkmd32.sys','dxgkrnl.sys','dxgmms1.sys','dxgmms2.sys','win32k.sys','win32kbase.sys','win32kfull.sys','cdd.dll','dxgkrnl.sys','watchdog.sys','monitor.sys')) {
        $p = "C:\Windows\System32\drivers\$f"
        if (Test-Path $p) {
            $i = Get-Item $p
            Write-Host ("    {0,-22} {1,12:N0} B  {2}   {3}" -f $f, $i.Length, $i.LastWriteTime.ToString('yyyy-MM-dd'), $i.VersionInfo.FileVersion)
        }
    }
    foreach ($f in @('cdd.dll','win32k.sys','win32kbase.sys','win32kfull.sys')) {
        $p = "C:\Windows\System32\$f"
        if (Test-Path $p) {
            $i = Get-Item $p
            Write-Host ("    {0,-22} {1,12:N0} B  {2}   {3}" -f $f, $i.Length, $i.LastWriteTime.ToString('yyyy-MM-dd'), $i.VersionInfo.FileVersion)
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'B. TDR（显示驱动停止响应）与显示相关事件全历史'
try {
    $ids = 4101,4102,4103,4104,4098,4105,4106,4107,4108,4109,4113
    $ev = @(Get-WinEvent -LogName System -MaxEvents 4000 -ErrorAction SilentlyContinue | Where-Object { $_.Id -in $ids })
    Write-Host ("  System 日志里显示相关事件 {0} 条" -f $ev.Count)
    $ev | Group-Object Id | Sort-Object { [int]$_.Name } | ForEach-Object { Write-Host ("    ID {0,-6} {1,4} 条" -f $_.Name, $_.Count) }
    foreach ($e in ($ev | Sort-Object TimeCreated -Descending | Select-Object -First 12)) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 100) { $m = $m.Substring(0, 100) }
        Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
    Sub 'Kernel-PnP 里与显示设备相关的记录'
    $pnp = @(Get-WinEvent -LogName 'Microsoft-Windows-Kernel-PnP/Configuration' -MaxEvents 300 -ErrorAction SilentlyContinue |
             Where-Object { $_.Message -match '显示|Display|显卡|PCI\\VEN_1002|PCI\\VEN_8086' })
    Write-Host ("  命中 {0} 条" -f $pnp.Count)
    foreach ($e in ($pnp | Sort-Object TimeCreated -Descending | Select-Object -First 10)) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 100) { $m = $m.Substring(0, 100) }
        Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'C. Kernel-Power 睡眠/恢复事件（对照 86 秒的 DeviceResumeTime）'
try {
    $ev = @(Get-WinEvent -LogName System -MaxEvents 4000 -ErrorAction SilentlyContinue |
            Where-Object { $_.ProviderName -eq 'Microsoft-Windows-Kernel-Power' } |
            Sort-Object TimeCreated -Descending | Select-Object -First 30)
    Write-Host ("  Kernel-Power 最近 {0} 条" -f $ev.Count)
    Write-Host ''
    foreach ($e in $ev) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 108) { $m = $m.Substring(0, 108) }
        Write-Host ("    [{0,-5}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
    Sub 'Session Manager\Power 里与"恢复/休眠"有关的耗时值'
    $p = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power'
    foreach ($n in @('DeviceResumeTime','TotalResumeTime','ResumeHiberFileTime','ResumeInitTime','ResumeDecompressTime','ResumeMapTime','ResumeIoTime','TotalHibernateTime','HiberInitTime','HiberHiberFileTime','HybridBootAnimationTime','WatchdogResumeTimeout','POSTTime','BootmgrUserInputTime','FwPOSTTime')) {
        Write-Host ("    {0,-30} = {1}" -f $n, $p.$n)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'D. 开机窗口内（+4s ~ +140s）图形/PnP 相关日志'
try {
    $wa = $boot.AddSeconds(4); $wb = $boot.AddSeconds(140)
    foreach ($lg in @('Microsoft-Windows-Kernel-PnP/Configuration','Microsoft-Windows-Kernel-PnP/Driver Watchdog','Microsoft-Windows-DxgKrnl/Operational','Microsoft-Windows-DxgKrnl/Diagnostic','Microsoft-Windows-D3D10Level9/Operational','Microsoft-Windows-Kernel-Power/Diagnostic','Microsoft-Windows-Kernel-Power/Thermal-Operational')) {
        $c = @(Get-WinEvent -FilterHashtable @{ LogName = $lg; StartTime = $wa; EndTime = $wb } -MaxEvents 60 -ErrorAction SilentlyContinue)
        Write-Host ("  {0,-58} {1} 条" -f $lg, $c.Count)
        foreach ($e in ($c | Sort-Object TimeCreated | Select-Object -First 10)) {
            $off = ($e.TimeCreated - $boot).TotalSeconds
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 78) { $m = $m.Substring(0, 78) }
            Write-Host ('      +{0,-7:N1}s [{1,-6}] {2}' -f $off, $e.Id, $m)
        }
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'E. GDI 字体枚举实测（字体假设的最后一次机会）'
try {
    Add-Type -AssemblyName System.Drawing -ErrorAction SilentlyContinue
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $fc = New-Object System.Drawing.Text.InstalledFontCollection
    $sw.Stop()
    Write-Host ("  GDI 枚举已安装字体: {0:N3} 秒，共 {1} 个字族" -f $sw.Elapsed.TotalSeconds, $fc.Families.Count)
    $sw2 = [System.Diagnostics.Stopwatch]::StartNew()
    $fc2 = New-Object System.Drawing.Text.InstalledFontCollection
    $sw2.Stop()
    Write-Host ("  再来一次: {0:N3} 秒" -f $sw2.Elapsed.TotalSeconds)

    Sub 'Font Management / 字体链接配置'
    $p = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Font Management'
    foreach ($n in $p.PSObject.Properties) {
        if ($n.Name -like 'PS*') { continue }
        $v = $n.Value
        if ($v -is [array]) { $v = ('{0} 项' -f $v.Count) }
        $s = [string]$v
        if ($s.Length -gt 70) { $s = $s.Substring(0, 70) + '...' }
        Write-Host ("    {0,-38} = {1}" -f $n.Name, $s)
    }
    Sub 'C:\Windows\Fonts\StaticCache.dat'
    $sc = 'C:\Windows\Fonts\StaticCache.dat'
    if (Test-Path $sc) {
        $i = Get-Item $sc
        Write-Host ("    {0:N0} B   最后写入 {1}   (本次开机 {2})" -f $i.Length, $i.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'), $boot.ToString('yyyy-MM-dd HH:mm:ss'))
        $mins = [Math]::Abs(($i.LastWriteTime - $boot).TotalMinutes)
        Write-Host ("    距本次开机 {0:N1} 分钟{1}" -f $mins, $(if ($mins -lt 10) { '   <<<< 每次开机都重写！' } else { '' }))
    } else { Write-Host '    不存在' }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'F. powercfg 电源报告（能直接点名哪个设备慢）'
try {
    $outDir = 'C:\更新改造\win10-tune\_reports'
    if (-not (Test-Path $outDir)) { New-Item -ItemType Directory -Path $outDir -Force | Out-Null }
    Sub 'powercfg /sleepstudy'
    $r1 = Join-Path $outDir 'sleepstudy.xml'
    $o = & powercfg.exe /sleepstudy /output $r1 /xml 2>&1 | Out-String
    Write-Host ("    退出输出: {0}" -f ($o.Trim() -replace "`r`n", ' '))
    Write-Host ("    文件存在: {0}" -f (Test-Path $r1))
    if (Test-Path $r1) { Write-Host ("    大小: {0:N0} B" -f (Get-Item $r1).Length) }

    Sub 'powercfg /systempowerreport'
    $r2 = Join-Path $outDir 'syspower.html'
    $o2 = & powercfg.exe /systempowerreport /output $r2 2>&1 | Out-String
    Write-Host ("    退出输出: {0}" -f ($o2.Trim() -replace "`r`n", ' '))
    Write-Host ("    文件存在: {0}" -f (Test-Path $r2))
    if (Test-Path $r2) { Write-Host ("    大小: {0:N0} B" -f (Get-Item $r2).Length) }

    Sub 'powercfg /lastwake 与当前睡眠能力'
    Write-Host ((& powercfg.exe /lastwake 2>&1 | Out-String).Trim())
    $o3 = & powercfg.exe /a 2>&1 | Out-String
    foreach ($l in ($o3 -split "`r`n" | Select-Object -First 24)) { if ($l.Trim()) { Write-Host ("    {0}" -f $l.TrimEnd()) } }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

# =====================================================================
Head 'G. 显示类设备属性（含最近到达时间）'
try {
    foreach ($d in @(Get-PnpDevice -Class Display -ErrorAction SilentlyContinue)) {
        Write-Host ("  {0}" -f $d.FriendlyName)
        Write-Host ("     实例 {0}   状态 {1}" -f $d.InstanceId, $d.Status)
        foreach ($kn in @('DEVPKEY_Device_DriverVersion','DEVPKEY_Device_DriverDate','DEVPKEY_Device_LastArrivalDate','DEVPKEY_Device_ProblemCode','DEVPKEY_Device_DriverInfPath')) {
            $v = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $kn -ErrorAction SilentlyContinue).Data
            if ($v) { Write-Host ("     {0,-40} = {1}" -f $kn, $v) }
        }
    }
    Sub '所有 Error/Unknown 状态的"present"设备'
    foreach ($d in @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.Status -ne 'OK' })) {
        Write-Host ("    {0,-44} {1,-10} {2}" -f $d.FriendlyName, $d.Status, $d.InstanceId)
    }
} catch { Write-Host ("  !! 出错: {0}" -f $_.Exception.Message) }

Write-Host ''
Write-Host '----- GFX-DONE -----'
