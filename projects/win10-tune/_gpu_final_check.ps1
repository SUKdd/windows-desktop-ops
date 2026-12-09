# 回滚后完整状态核查
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(22) + ': ' + $v) }

Write-Host '===== 显示类设备 =====' -ForegroundColor Cyan
Get-PnpDevice -Class Display | ForEach-Object {
    KV ($_.Status + ' ' + $_.FriendlyName) ('Problem=' + $_.Problem)
    Write-Host ('      ' + $_.InstanceId)
}

Write-Host ''
Write-Host '===== 监视器归属 =====' -ForegroundColor Cyan
Get-PnpDevice -Class Monitor | ForEach-Object {
    $p = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
    $who = if ($p -like '*VEN_8086*') { 'Intel 核显' } elseif ($p -like '*VEN_1002*') { 'AMD 独显' } elseif ($p -like '*BasicDisplay*') { '基本显示驱动' } else { $p }
    KV ($_.Status + ' ' + $_.FriendlyName) ('<- ' + $who)
}

Write-Host ''
Write-Host '===== 当前 Intel 设备的绑定 =====' -ForegroundColor Cyan
$intel = Get-PnpDevice -Class Display | Where-Object { $_.FriendlyName -like '*HD Graphics*' } | Select-Object -First 1
if ($intel) {
    KV '实例ID' $intel.InstanceId
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $intel.InstanceId
    KV 'Service' (Get-ItemProperty -Path $k -Name Service).Service
    KV 'Driver' (Get-ItemProperty -Path $k -Name Driver).Driver
    KV 'ConfigFlags' (Get-ItemProperty -Path $k -Name ConfigFlags).ConfigFlags
    KV '子设备' ((Get-PnpDeviceProperty -InstanceId $intel.InstanceId -KeyName 'DEVPKEY_Device_Children').Data -join ' | ')
} else { Write-Host '  没找到 Intel HD Graphics 设备' -ForegroundColor Red }

Write-Host ''
Write-Host '===== BasicDisplay =====' -ForegroundColor Cyan
$bd = Get-PnpDevice -InstanceId 'ROOT\BasicDisplay\0000'
KV '状态' ($bd.Status + ' / ' + $bd.Problem)
KV '挂屏' ((Get-PnpDeviceProperty -InstanceId 'ROOT\BasicDisplay\0000' -KeyName 'DEVPKEY_Device_Children').Data -join ' | ')

Write-Host ''
Write-Host '===== 服务 =====' -ForegroundColor Cyan
foreach ($s in @('igfx', 'amdkmdap', 'BasicDisplay', 'BasicRender')) {
    $sv = Get-Service $s
    KV $s ($(if ($sv) { $sv.Status.ToString() + ' / ' + $sv.StartType } else { '不存在' }))
}

Write-Host ''
Write-Host '===== 显示输出 =====' -ForegroundColor Cyan
KV '分辨率' ((([System.Windows.Forms.Screen]::PrimaryScreen).Bounds | ForEach-Object { $_.Width.ToString() + 'x' + $_.Height }) -join '')
KV '色深' ([System.Windows.Forms.Screen]::PrimaryScreen.BitsPerPixel.ToString() + ' 位')
KV '所有屏' (([System.Windows.Forms.Screen]::AllScreens | ForEach-Object { $_.DeviceName + ' ' + $_.Bounds.Width + 'x' + $_.Bounds.Height }) -join ' | ')
$b = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightness
KV '亮度' ($(if ($b) { $b.CurrentBrightness.ToString() + '%  可调级别 ' + $b.Level } else { '不可用' }))
KV '亮度调节接口' ($(if (Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightnessMethods) { '有' } else { '无' }))

Write-Host ''
Write-Host '===== 类键 =====' -ForegroundColor Cyan
foreach ($n in @('0000', '0001')) {
    $p = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\' + $n
    if (Test-Path $p) {
        $v = Get-ItemProperty $p
        KV ('[' + $n + ']') $v.DriverDesc
        KV '    UserModeDriverName' $v.UserModeDriverName
        KV '    OpenGLDriverName' $v.OpenGLDriverName
        KV '    Save 残留' $v.UserModeDriverNameSave
    }
}

Write-Host ''
Write-Host '===== 保持任务 =====' -ForegroundColor Cyan
KV 'WB_KeepIGfx' ($(if (Get-ScheduledTask -TaskName 'WB_KeepIGfx') { '还在（应已移除）' } else { '已移除 ✓' }))
