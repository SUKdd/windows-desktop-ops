# =====================================================================
#  最后一条线索：磁盘到底跑在 AHCI 还是 IDE(兼容) 模式
#  WMI 把这块 BR120G 报成 InterfaceType=IDE，这可能是真的（少了 NCQ，
#  随机读写会烂到爆，正好解释开机时大量小文件读取被拖住），
#  也可能只是 WMI 的老毛病。用 Storage 模块和驱动绑定来确认。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 74); Write-Host "  $t"; Write-Host ('=' * 74) }

Head '1. Storage 模块报告（最权威）'
Get-PhysicalDisk | ForEach-Object {
    Write-Host ("  FriendlyName : {0}" -f $_.FriendlyName)
    Write-Host ("  MediaType    : {0}" -f $_.MediaType)
    Write-Host ("  BusType      : {0}     <-- 应该是 SATA" -f $_.BusType)
    Write-Host ("  Size         : {0:N1} GB" -f ($_.Size / 1GB))
    Write-Host ("  HealthStatus : {0} / {1}" -f $_.HealthStatus, $_.OperationalStatus)
    Write-Host ''
}
Get-Disk | ForEach-Object {
    Write-Host ("  Disk {0}: BusType={1}  PartitionStyle={2}  Health={3}" -f $_.Number, $_.BusType, $_.PartitionStyle, $_.HealthStatus)
}

Head '2. 存储控制器驱动绑定（谁在驱动这个控制器）'
Get-PnpDevice -Class 'SCSIAdapter', 'HDC' | Where-Object { $_.Status -eq 'OK' } | ForEach-Object {
    Write-Host ("  {0}" -f $_.FriendlyName)
    Write-Host ("    InstanceId = {0}" -f $_.InstanceId)
    Write-Host ("    Class      = {0}" -f $_.Class)
}
Write-Host ''
Write-Host '  控制器服务名（关键）：'
Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPClass -in 'SCSIAdapter', 'HDC' } | ForEach-Object {
    Write-Host ("    {0,-52} Service={1}" -f $_.Name, $_.Service)
}

Head '3. 驱动启动类型（pciide=IDE兼容, msahci/storahci=AHCI）'
$map = @{ 0 = 'Boot'; 1 = 'System'; 2 = '自动'; 3 = '手动'; 4 = '禁用' }
foreach ($d in @('pciide', 'msahci', 'storahci', 'iaStorA', 'iaStorAV', 'iaStorV', 'amdsata', 'amdxata', 'atapi', 'intelide')) {
    $p = "HKLM:\SYSTEM\CurrentControlSet\Services\$d"
    if (Test-Path $p) {
        $s = (Get-ItemProperty $p -Name Start).Start
        Write-Host ("  {0,-12} Start={1} ({2})" -f $d, $s, $map[[int]$s])
    } else { Write-Host ("  {0,-12} 不存在" -f $d) }
}

Head '4. 控制器当前的电源/链路设置'
$cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e96a-e325-11ce-bfc1-08002be10318}'
Get-ChildItem $cls | Where-Object { $_.PSChildName -match '^\d{4}$' } | ForEach-Object {
    $p = Get-ItemProperty $_.PSPath
    if ($p.DriverDesc -or $p.'MatchingDeviceId') {
        Write-Host ("  [{0}] {1}" -f $_.PSChildName, $p.DriverDesc)
        Write-Host ("      MatchingDeviceId = {0}" -f $p.'MatchingDeviceId')
        Write-Host ("      Driver           = {0}" -f $p.Driver)
        foreach ($k in @('LPM','LPMDSTATE','DIPM','AHCI Link Power Management - Adaptive','AHCI Link Power Management - HIPM/DIPM')) {
            if ($p.PSObject.Properties.Name -contains $k) { Write-Host ("      {0} = {1}" -f $k, $p.$k) }
        }
    }
}

Head '5. 磁盘空闲/电源相关'
Write-Host '  powercfg 磁盘超时:'
$dg = (& powercfg.exe /query SCHEME_CURRENT SUB_DISK 2>&1 | Out-String)
Write-Host ("    " + ($dg.Trim() -replace "`r`n", "`r`n    ").Substring(0, [Math]::Min(700, $dg.Trim().Length)))

Head '6. 开机时磁盘相关的错误/警告（全历史）'
$dsk = @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='disk','storahci','iaStorA','atapi','Ntfs','volmgr'} -MaxEvents 200 -ErrorAction SilentlyContinue)
$dsk = @($dsk | Where-Object { $_.LevelDisplayName -in '错误','警告','Error','Warning' })
Write-Host ("  磁盘类错误/警告共 {0} 条，最近 12 条：" -f $dsk.Count)
foreach ($e in ($dsk | Sort-Object TimeCreated -Descending | Select-Object -First 12)) {
    $m = ($e.Message -replace "`r`n", ' ')
    if ($m.Length -gt 100) { $m = $m.Substring(0, 100) }
    Write-Host ("    [{0}] {1} {2}  {3}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm'), $e.ProviderName, $m)
}

Write-Host ''
Write-Host '----- STORAGE-DONE -----'
