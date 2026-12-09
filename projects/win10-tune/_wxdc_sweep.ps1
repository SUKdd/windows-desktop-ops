# 只读扫尾：全盘找 OneThingPcLite / gulu / 网心 的残留。不做任何修改。
$ErrorActionPreference = 'SilentlyContinue'
$pat = 'OneThingPcLite|oneThing|Gulu|gulu|网心'
function Head($t) { Write-Host ''; Write-Host ('=' * 66); Write-Host "  $t"; Write-Host ('=' * 66) }

Head '1. 注册表：HKLM\SOFTWARE'
$hits = 0
Get-ChildItem 'HKLM:\SOFTWARE' -Recurse -Depth 4 | ForEach-Object {
    if ($_.PSChildName -match $pat) { Write-Host ("  KEY  {0}" -f $_.Name); $script:hits++ }
}
Write-Host ("  命中 {0} 条" -f $hits)

Head '2. 注册表：卸载列表 + Run + 服务显示名'
Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall',
             'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall' |
    ForEach-Object {
        $d = (Get-ItemProperty $_.PSPath).DisplayName
        if ($d -match $pat) { Write-Host ("  UNINSTALL  {0}  ->  {1}" -f $_.PSChildName, $d) }
    }
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
                 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
                 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run' |
    ForEach-Object { $_.PSObject.Properties | Where-Object { $_.Value -match $pat -or $_.Name -match $pat } |
        ForEach-Object { Write-Host ("  RUN  {0} = {1}" -f $_.Name, $_.Value) } }
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' | ForEach-Object {
    $ip = (Get-ItemProperty $_.PSPath).ImagePath
    $dn = (Get-ItemProperty $_.PSPath).DisplayName
    if ($ip -match $pat -or $dn -match $pat) { Write-Host ("  SERVICE  {0}  ImagePath={1}  DisplayName={2}" -f $_.PSChildName, $ip, $dn) }
}
Write-Host '  （以上无输出即为干净）'

Head '3. 磁盘目录'
$roots = @('C:\Program Files', 'C:\Program Files (x86)', 'C:\ProgramData',
           $env:LOCALAPPDATA, $env:APPDATA, 'C:\Users')
foreach ($r in $roots) {
    if (-not (Test-Path $r)) { continue }
    $found = @(Get-ChildItem $r -Directory -Force -ErrorAction SilentlyContinue |
               Where-Object { $_.Name -match $pat })
    foreach ($f in $found) {
        $n = @(Get-ChildItem $f.FullName -Recurse -Force -File -ErrorAction SilentlyContinue).Count
        Write-Host ("  DIR  {0}   ({1} 个文件)" -f $f.FullName, $n)
    }
}
Write-Host '  （以上无输出即为干净）'

Head '4. PendingFileRenameOperations（重启后待删队列）'
$pfro = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name PendingFileRenameOperations).PendingFileRenameOperations
if ($pfro) { Write-Host ("  有 {0} 条待处理项：" -f @($pfro).Count); @($pfro) | ForEach-Object { Write-Host ("    {0}" -f $_) } }
else { Write-Host '  空（干净）' }

Head '5. 备份文件（回滚用）'
$bk = 'C:\更新改造\win10-tune\_backup'
if (Test-Path $bk) { Get-ChildItem $bk -Force | Sort-Object LastWriteTime -Descending | Select-Object -First 12 |
    ForEach-Object { Write-Host ("  {0}  {1} B  {2}" -f $_.Name, $_.Length, $_.LastWriteTime.ToString('MM-dd HH:mm')) } }
else { Write-Host '  备份目录不存在' }

Write-Host ''
Write-Host '----- SWEEP-DONE -----'
