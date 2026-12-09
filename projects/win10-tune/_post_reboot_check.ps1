# 重启后复核：IE 是否已真正禁用 + 系统是否正常
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  重启后复核                                   #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

Sec '1. 开机时间'
$Boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Host ('  本次开机: ' + $Boot)
Write-Host ('  已运行  : ' + [math]::Round(((Get-Date) - $Boot).TotalSeconds, 0) + ' 秒')

Sec '2. IE 可选功能状态（期望 Disabled）'
$Feat = Get-WindowsOptionalFeature -Online -FeatureName 'Internet-Explorer-Optional-amd64'
$Col = if ($Feat.State -eq 'Disabled') { 'Green' } else { 'Yellow' }
Write-Host ('  状态: ' + $Feat.State) -ForegroundColor $Col

Sec '3. 开始菜单 / 桌面还有没有 IE 入口'
$Left = @()
foreach ($Dir in @('C:\ProgramData\Microsoft\Windows\Start Menu', "$env:APPDATA\Microsoft\Windows\Start Menu", "$env:USERPROFILE\Desktop", 'C:\Users\Public\Desktop')) {
    foreach ($Sh in @(Get-ChildItem $Dir -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'Internet Explorer|iexplore' })) {
        $Left += $Sh.FullName
    }
}
if ($Left.Count -eq 0) {
    Write-Host '  没有 IE 入口了' -ForegroundColor Green
} else {
    foreach ($One in $Left) { Write-Host ('  还剩: ' + $One) -ForegroundColor Yellow }
}

Sec '4. Edge 是否正常'
$EdgeExe = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
if (Test-Path $EdgeExe) {
    Write-Host ('  Edge v' + (Get-Item $EdgeExe).VersionInfo.FileVersion + '  正常') -ForegroundColor Green
}
$Http = Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice' -ErrorAction SilentlyContinue
Write-Host ('  默认浏览器: ' + $Http.ProgId)

Sec '5. 桌面与显示是否正常'
$Exp = Get-Process explorer -ErrorAction SilentlyContinue
Write-Host ('  explorer: ' + $(if ($Exp) { 'PID ' + ($Exp.Id -join ', ') } else { '没在跑！' }))
foreach ($Disp in @(Get-PnpDevice -Class Display)) {
    Write-Host ('  [' + $Disp.Status + '] ' + $Disp.FriendlyName)
}
$OkMon = @(Get-PnpDevice -Class Monitor | Where-Object { $_.Status -eq 'OK' })
Write-Host ('  正常监视器: ' + $OkMon.Count + ' 个')
foreach ($Mon in $OkMon) {
    $Par = (Get-PnpDeviceProperty -InstanceId $Mon.InstanceId -KeyName 'DEVPKEY_Device_Parent' -ErrorAction SilentlyContinue).Data
    Write-Host ('      ' + $Mon.InstanceId) -ForegroundColor DarkGray
    Write-Host ('        父设备: ' + $Par) -ForegroundColor DarkGray
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
