# 修核显 · 第 2 步：验证内屏归属 / 亮度 / 加速
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(22) + ': ' + $v) }
Add-Type -AssemblyName System.Windows.Forms

$INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$AMD  = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  修核显 第2步：验证效果                       #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Sec '1. 内屏现在挂在谁下面（判据核心）'
Get-PnpDevice -Class Monitor | ForEach-Object {
    $par = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
    $mark = if ($par -like '*VEN_8086*') { '  <<< 回到 Intel 核显了' }
            elseif ($par -like '*VEN_1002*') { '  <<< 挂在 AMD 独显上' }
            elseif ($par -like '*BasicDisplay*') { '  <<< 还是基本显示驱动（没修好）' }
            else { '' }
    Write-Host ('  [' + $_.Status + '] ' + $_.FriendlyName) -ForegroundColor Yellow
    KV '    父设备' ($par + $mark)
}

Sec '2. 两张显卡的子设备'
foreach ($g in @(@{ n = 'Intel HD 3000'; i = $INST }, @{ n = 'AMD HD 7400M'; i = $AMD })) {
    $c = (Get-PnpDeviceProperty -InstanceId $g.i -KeyName 'DEVPKEY_Device_Children').Data
    KV ($g.n) ($(if ($c) { ($c -join ' | ') } else { '（无）' }))
}

Sec '3. 设备与服务状态'
Get-PnpDevice -Class Display | ForEach-Object { KV ($_.Status + ' ' + $_.FriendlyName) ('Problem=' + $_.Problem) }
foreach ($s in @('igfx', 'amdkmdap', 'BasicDisplay', 'BasicRender', 'dxgkrnl')) {
    $sv = Get-Service $s
    KV $s ($(if ($sv) { $sv.Status.ToString() } else { '（不存在）' }))
}

Sec '4. 亮度：能不能调了'
$b = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightness
if ($b) {
    KV 'WMI 亮度' ('当前 ' + $b.CurrentBrightness + '%')
    KV '可调级别' $b.Level
} else { Write-Host '  WMI 亮度接口：仍不可用' -ForegroundColor Red }
$bm = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightnessMethods
KV '调节方法' ($(if ($bm) { '有' } else { '无' }))

Sec '5. 驱动绑定复核'
KV 'Service' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10' -Name Service).Service
KV 'UserModeDriverName' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001' -Name UserModeDriverName).UserModeDriverName
KV 'OpenGLDriverName' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001' -Name OpenGLDriverName).OpenGLDriverName
KV 'Save 残留' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001' -Name UserModeDriverNameSave).UserModeDriverNameSave
KV 'ConfigFlags' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10' -Name ConfigFlags).ConfigFlags

Sec '6. 屏幕'
KV '分辨率' ((([System.Windows.Forms.Screen]::PrimaryScreen).Bounds | ForEach-Object { $_.Width.ToString() + ' x ' + $_.Height }) -join '')
KV '色深' ([System.Windows.Forms.Screen]::PrimaryScreen.BitsPerPixel.ToString() + ' 位')
KV '所有屏幕' (([System.Windows.Forms.Screen]::AllScreens | ForEach-Object { $_.DeviceName + ' ' + $_.Bounds.Width + 'x' + $_.Bounds.Height }) -join ' | ')
KV 'dwm' (@(Get-Process dwm).Count.ToString() + ' 个进程')

Sec '7. 保持任务是否还在'
$t = Get-ScheduledTask -TaskName WB_KeepIGfx
KV 'WB_KeepIGfx' ($(if ($t) { $t.State.ToString() } else { '不存在' }))
Get-Content 'C:\更新改造\win10-tune\_logs\keep_igfx.log' -Tail 3 | ForEach-Object { Write-Host ('  ' + $_) }

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  验证结束                                   #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
