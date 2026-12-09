# 快速验收：亮度 / 加速 / 内屏
$ErrorActionPreference = 'SilentlyContinue'
Add-Type -AssemblyName System.Windows.Forms
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(20) + ': ' + $v) }
$INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$AMD  = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'

Write-Host '===== 快速验收 =====' -ForegroundColor Cyan
$d = Get-PnpDevice -InstanceId $INST
KV 'Intel 核显' ($d.Status + ' / ' + $d.Problem)
KV 'igfx 服务' ((Get-Service igfx).Status)
$a = Get-PnpDevice -InstanceId $AMD
KV 'AMD 独显' ($a.Status + ' / ' + $a.Problem + '  (禁用是预期的)')
$kid = (Get-PnpDeviceProperty -InstanceId 'ROOT\BasicDisplay\0000' -KeyName 'DEVPKEY_Device_Children').Data
KV 'BasicDisplay 挂屏' ($(if ($kid) { '有 -> ' + ($kid -join ',') } else { '无（已让位）' }))
foreach ($m in (Get-PnpDevice -Class Monitor)) {
    $p = (Get-PnpDeviceProperty -InstanceId $m.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
    KV ('  监视器 ' + $m.Status) ($m.FriendlyName + '  <- ' + $(if ($p -like '*VEN_8086*') { 'Intel 核显' } elseif ($p -like '*VEN_1002*') { 'AMD 独显' } elseif ($p -like '*BasicDisplay*') { '基本显示驱动' } else { $p }))
}
Write-Host '  --- 亮度 ---' -ForegroundColor Yellow
$b = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightness
if ($b) { KV '  当前亮度' ($b.CurrentBrightness.ToString() + '%'); KV '  可调级别' $b.Level } else { Write-Host '    WMI 亮度：不可用' -ForegroundColor Red }
$bm = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightnessMethods
KV '  调节接口' ($(if ($bm) { '有' } else { '无' }))
Write-Host '  --- 屏幕 ---' -ForegroundColor Yellow
KV '  分辨率' ((([System.Windows.Forms.Screen]::PrimaryScreen).Bounds | ForEach-Object { $_.Width.ToString() + 'x' + $_.Height }) -join '')
KV '  色深' ([System.Windows.Forms.Screen]::PrimaryScreen.BitsPerPixel.ToString() + ' 位')
KV '  dwm' (@(Get-Process dwm).Count.ToString() + ' 个')
Write-Host '  --- 保持任务 ---' -ForegroundColor Yellow
$t = Get-ScheduledTask -TaskName 'WB_KeepIGfx'
KV '  WB_KeepIGfx' ($(if ($t) { $t.State.ToString() } else { '不存在' }))
Write-Host '===== 完 =====' -ForegroundColor Cyan
