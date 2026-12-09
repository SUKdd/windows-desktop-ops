# =====================================================================
#  卷 / 休眠 / 第二块盘 —— 三件事一起查
#    A. 所有卷的可用空间和"脏位"（D: 曾被报文件系统损坏）
#    B. 快速启动到底有没有在工作（HiberbootEnabled=1 但 hiberfil.sys 疑似不存在）
#    C. "磁盘 1" 是什么（06-24 报过 IO 重试）
#  全部只读，不做任何修改。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 74); Write-Host "  $t"; Write-Host ('=' * 74) }

Head 'A. 所有卷（含未挂载的）'
Get-CimInstance Win32_Volume | Sort-Object DriveLetter | ForEach-Object {
    $dl = $_.DriveLetter
    if (-not $dl) { $dl = '(无盘符)' }
    $free = if ($_.Capacity) { '{0:N1} GB' -f ($_.FreeSpace / 1GB) } else { '-' }
    $cap  = if ($_.Capacity) { '{0:N1} GB' -f ($_.Capacity / 1GB) } else { '-' }
    $pct  = if ($_.Capacity) { '{0:P0}' -f ($_.FreeSpace / $_.Capacity) } else { '-' }
    Write-Host ("  {0,-10} {1,-10} 可用 {2,-11} 占 {3,-5}  FS={4,-6} Label={5}" -f $dl, $cap, $free, $pct, $_.FileSystem, $_.Label)
    if ($dl -ne '(无盘符)') { Write-Host ("             {0}" -f $_.Name) }
}

Write-Host ''
Write-Host '  各卷"脏位"（dirty = 上次没干净卸载 / 有待处理的文件系统问题）:'
foreach ($v in (Get-CimInstance Win32_Volume | Where-Object { $_.DriveLetter })) {
    $d = $v.DriveLetter
    $out = (& fsutil.exe dirty query $d 2>&1 | Out-String).Trim()
    Write-Host ("    {0}  {1}" -f $d, $out)
}

Write-Host ''
Write-Host '  D: 的详细信息:'
$dvol = Get-CimInstance Win32_Volume -Filter "DriveLetter='D:'"
if ($dvol) {
    Write-Host ("    Name        = {0}" -f $dvol.Name)
    Write-Host ("    FileSystem  = {0}  Label={1}" -f $dvol.FileSystem, $dvol.Label)
    Write-Host ("    Capacity    = {0:N1} GB   Free = {1:N1} GB" -f ($dvol.Capacity/1GB), ($dvol.FreeSpace/1GB))
    Write-Host ("    DeviceID    = {0}" -f $dvol.DeviceID)
} else { Write-Host '    D: 当前不存在' }
Get-Partition | Sort-Object DiskNumber, PartitionNumber | ForEach-Object {
    $dl = if ($_.DriveLetter) { $_.DriveLetter } else { '-' }
    Write-Host ("    磁盘{0} 分区{1}  盘符={2}  {3:N1} GB  类型={4}" -f $_.DiskNumber, $_.PartitionNumber, $dl, ($_.Size/1GB), $_.Type)
}

Head 'B. 快速启动到底有没有在工作'
$hb = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled
Write-Host ("  HiberbootEnabled（注册表）= {0}   (1=开)" -f $hb)
Write-Host ("  HibernateEnabled           = {0}" -f (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power').HibernateEnabled)
Write-Host ''
Write-Host '  hiberfil.sys 检查（三种方法互相印证）:'
Write-Host ("    Test-Path              = {0}" -f (Test-Path 'C:\hiberfil.sys'))
$gi = Get-Item 'C:\hiberfil.sys' -Force
if ($gi) { Write-Host ("    Get-Item -Force        = 存在，{0:N0} MB，改于 {1}" -f ($gi.Length/1MB), $gi.LastWriteTime) }
else { Write-Host '    Get-Item -Force        = 不存在' }
$dirOut = (& cmd.exe /c 'dir /a:h C:\hiberfil.sys' 2>&1 | Out-String).Trim()
Write-Host ("    cmd dir /a:h           = {0}" -f ($dirOut -replace "`r`n", ' | '))
Write-Host ''
Write-Host '  powercfg 报告的休眠能力:'
$pa = (& powercfg.exe /a 2>&1 | Out-String)
foreach ($ln in ($pa -split "`r?`n")) {
    if ($ln.Trim()) { Write-Host ("    " + $ln.Trim()) }
}
Write-Host ''
Write-Host '  上次是"重启"还是"关机再开"？（事件 41 = 异常断电，1074/6006 = 正常关机）'
Get-WinEvent -FilterHashtable @{LogName='System'; Id=41,1074,6006,6008,109} -MaxEvents 8 -ErrorAction SilentlyContinue |
    Sort-Object TimeCreated -Descending | ForEach-Object {
        $m = ($_.Message -replace "`r`n", ' ')
        if ($m.Length -gt 90) { $m = $m.Substring(0, 90) }
        Write-Host ("    [{0}] {1}  {2}" -f $_.Id, $_.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }

Head 'C. "磁盘 1" 是什么（06-24 报过 IO 重试）'
Get-Disk | Sort-Object Number | ForEach-Object {
    Write-Host ("  磁盘 {0}: {1}" -f $_.Number, $_.FriendlyName)
    Write-Host ("    BusType={0}  Size={1:N1} GB  PartitionStyle={2}  Health={3}  Operational={4}" -f `
        $_.BusType, ($_.Size/1GB), $_.PartitionStyle, $_.HealthStatus, $_.OperationalStatus)
}
Write-Host ''
Write-Host '  磁盘 1 对应的 PnP 设备:'
Get-PnpDevice -Class DiskDrive | ForEach-Object {
    Write-Host ("    {0}" -f $_.FriendlyName)
    Write-Host ("      Status={0}  InstanceId={1}" -f $_.Status, $_.InstanceId)
}
Write-Host ''
Write-Host '  可移动/存储类设备（读卡器、U盘、光驱）:'
Get-CimInstance Win32_DiskDrive | ForEach-Object {
    Write-Host ("    {0}  接口={1}  可移动={2}  分区数={3}  容量={4:N1} GB" -f `
        $_.Model, $_.InterfaceType, $_.MediaType, $_.Partitions, ($_.Size/1GB))
}

Write-Host ''
Write-Host '----- VOLUMES-DONE -----'
