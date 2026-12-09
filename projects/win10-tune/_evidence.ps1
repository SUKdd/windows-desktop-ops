# =====================================================================
#  那 110 秒在等谁？针对几个高概率原因取证
#    1. 字体（csrss 初始化会话时会加载字体，字体多/缓存坏会让会话初始化极慢）
#    2. CPU 是否被锁在最低频率（老笔记本电池坏掉的经典症状）
#    3. 磁盘可用空间 / 页面文件
#    4. Session Manager 里有没有陈旧残留项
#    5. SATA 链路速率
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 76); Write-Host "  $t"; Write-Host ('=' * 76) }

# ---------------------------------------------------------------- 1
Head '1. 字体（csrss 初始化交互会话时要处理字体）'
$fd = 'C:\Windows\Fonts'
$files = @(Get-ChildItem $fd -Force -File)
$ttf = @($files | Where-Object { $_.Extension -match 'ttf|otf|ttc|fon' })
$totalMB = [math]::Round(($files | Measure-Object Length -Sum).Sum / 1MB, 1)
Write-Host ("  C:\Windows\Fonts : {0} 个文件（字体 {1} 个）/ {2} MB" -f $files.Count, $ttf.Count, $totalMB)
$reg = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
$regCount = @($reg.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' }).Count
Write-Host ("  注册表登记的字体数 = {0}" -f $regCount)

$fn = 'C:\Windows\System32\FNTCACHE.DAT'
if (Test-Path $fn) {
    $i = Get-Item $fn -Force
    Write-Host ("  FNTCACHE.DAT : {0:N1} MB  修改于 {1}" -f ($i.Length / 1MB), $i.LastWriteTime)
} else { Write-Host '  FNTCACHE.DAT : 不存在' }

$fc = 'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache'
if (Test-Path $fc) {
    $fcf = @(Get-ChildItem $fc -Recurse -Force -File)
    $fcsz = ($fcf | Measure-Object Length -Sum).Sum
    Write-Host ("  FontCache 目录 : {0} 个文件 / {1:N1} MB" -f $fcf.Count, ($fcsz / 1MB))
    $fcf | Sort-Object Length -Descending | Select-Object -First 5 |
        ForEach-Object { Write-Host ("      {0,12:N0} B  {1}" -f $_.Length, $_.Name) }
} else { Write-Host '  FontCache 目录 : 不存在' }
Write-Host ("  FontCache 服务 = {0} / {1}" -f (Get-Service FontCache).Status, (Get-Service FontCache).StartType)

# ---------------------------------------------------------------- 2
Head '2. CPU 频率 / 电源策略（老笔记本电池坏掉会被锁在最低频）'
$cpu = Get-CimInstance Win32_Processor
foreach ($c in $cpu) {
    Write-Host ("  {0}" -f $c.Name)
    Write-Host ("    当前频率 CurrentClockSpeed = {0} MHz" -f $c.CurrentClockSpeed)
    Write-Host ("    最大频率 MaxClockSpeed     = {0} MHz" -f $c.MaxClockSpeed)
    Write-Host ("    负载 LoadPercentage        = {0} %" -f $c.LoadPercentage)
}
Write-Host ''
$bat = Get-CimInstance Win32_Battery
if ($bat) {
    foreach ($b in $bat) {
        Write-Host ("  电池: {0}  状态码={1} 剩余容量={2} mWh  设计容量={3} mWh" -f $b.Name, $b.BatteryStatus, $b.EstimatedChargeRemaining, $b.DesignCapacity)
    }
} else { Write-Host '  电池: 系统报告没有电池（可能是台式机，或电池被识别为不存在）' }
Write-Host ''
Write-Host '  当前电源计划:'
$act = (& powercfg.exe /getactivescheme 2>&1 | Out-String).Trim()
Write-Host ("    {0}" -f $act)

# 实测：跑 2 秒纯计算，看实际能跑到多少频率
Write-Host ''
Write-Host '  实测满载频率（跑 2 秒整数运算，取采样最大值）:'
$maxSeen = 0
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$x = 0
while ($sw.Elapsed.TotalSeconds -lt 2) {
    for ($i = 0; $i -lt 200000; $i++) { $x = ($x + $i) % 1000003 }
    $cur = (Get-CimInstance Win32_Processor | Measure-Object -Property CurrentClockSpeed -Maximum).Maximum
    if ($cur -gt $maxSeen) { $maxSeen = $cur }
}
Write-Host ("    实测峰值 = {0} MHz   （标称最大 {1} MHz，比值 {2:P0}）" -f $maxSeen, $cpu[0].MaxClockSpeed, ($maxSeen / $cpu[0].MaxClockSpeed))

# ---------------------------------------------------------------- 3
Head '3. 磁盘可用空间 / 页面文件'
Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
    Write-Host ("  {0}  总 {1:N1} GB  可用 {2:N1} GB  ({3:P1})" -f $_.DeviceID, ($_.Size/1GB), ($_.FreeSpace/1GB), ($_.FreeSpace/$_.Size))
}
Write-Host ''
Write-Host ("  自动管理页面文件 = {0}" -f (Get-CimInstance Win32_ComputerSystem).AutomaticManagedPagefile)
$mm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management'
Write-Host ("  PagingFiles                 = {0}" -f ($mm.PagingFiles -join ' | '))
Write-Host ("  ClearPageFileAtShutdown     = {0}" -f $mm.ClearPageFileAtShutdown)
Write-Host ("  LargeSystemCache            = {0}" -f $mm.LargeSystemCache)
Write-Host ("  DisablePagingExecutive      = {0}" -f $mm.DisablePagingExecutive)
Write-Host ''
Write-Host '  磁盘型号与链路:'
Get-CimInstance Win32_DiskDrive | ForEach-Object {
    Write-Host ("  {0}" -f $_.Model)
    Write-Host ("    接口 {0}  固件 {1}  容量 {2:N1} GB" -f $_.InterfaceType, $_.FirmwareRevision, ($_.Size/1GB))
}
Get-CimInstance -Namespace root\wmi -ClassName MSFT_Disk -ErrorAction SilentlyContinue | Out-Null
$smart = Get-CimInstance -Namespace root\wmi -ClassName MSStorageDriver_FailurePredictStatus -ErrorAction SilentlyContinue
foreach ($s in $smart) { Write-Host ("  SMART 预测故障 = {0}  原因={1}" -f $s.PredictFailure, $s.Reason) }

# ---------------------------------------------------------------- 4
Head '4. Session Manager 里有没有陈旧残留项'
$sm = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
Write-Host '  SubSystems（SMSS 会按这里启动子系统）:'
$sub = Get-ItemProperty "$sm\SubSystems"
foreach ($n in ($sub.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' })) {
    $v = $n.Value
    if ($v -is [array]) { $v = $v -join ' ;; ' }
    if ($v.Length -gt 150) { $v = $v.Substring(0, 150) + '...' }
    Write-Host ("    {0,-10} = {1}" -f $n.Name, $v)
}
Write-Host ''
$ac = Get-ItemProperty "$sm\AppCertDlls"
if ($ac) {
    Write-Host '  AppCertDlls（csrss 会加载，指向不存在文件会卡）:'
    foreach ($n in ($ac.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' })) {
        $exists = Test-Path $n.Value
        Write-Host ("    {0,-14} = {1}   存在={2}" -f $n.Name, $n.Value, $exists)
    }
} else { Write-Host '  AppCertDlls: 无' }
Write-Host ("  BootExecute       = {0}" -f (($sm | Get-ItemProperty).BootExecute -join ' | '))
Write-Host ("  PendingFileRename = {0} 条" -f @((Get-ItemProperty $sm).PendingFileRenameOperations).Count)
foreach ($l in @((Get-ItemProperty $sm).PendingFileRenameOperations)) {
    if ($l) { Write-Host ("      {0}" -f $l) }
}

# ---------------------------------------------------------------- 5
Head '5. 老机器的开机自启/计划任务里有没有"等网络"的'
Write-Host '  计划任务中在"开机/登录"时触发且带延迟的:'
Get-ScheduledTask | Where-Object { $_.State -ne 'Disabled' -and $_.Triggers.CimClass.CimClassName -match 'Boot|Logon' } |
    ForEach-Object {
        $t = $_
        $delay = ''
        foreach ($tr in $t.Triggers) { if ($tr.Delay) { $delay = $tr.Delay } }
        Write-Host ("    {0,-46} 延迟={1}" -f $t.TaskName, $delay)
    }

Write-Host ''
Write-Host '----- EVIDENCE-DONE -----'
