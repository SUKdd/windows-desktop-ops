# 清理检查：我在老机器上留下的东西
$ErrorActionPreference = 'SilentlyContinue'

Write-Host '===== 1. 我注册的计划任务 =====' -ForegroundColor Cyan
$hit = Get-ScheduledTask | Where-Object { $_.TaskName -match 'WB_|Live|Mirror|KeepIGfx' }
if ($hit) {
    $hit | ForEach-Object { Write-Host ('  ' + $_.TaskName + '   状态=' + $_.State) -ForegroundColor Yellow }
} else { Write-Host '  没有（干净）' -ForegroundColor Green }

Write-Host ''
Write-Host '===== 2. 直播台进程 =====' -ForegroundColor Cyan
$p = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*Live_Mirror*' }
if ($p) { $p | ForEach-Object { Write-Host ('  PID ' + $_.ProcessId + '  直播台还在跑') -ForegroundColor Yellow } }
else { Write-Host '  没有（干净）' -ForegroundColor Green }

Write-Host ''
Write-Host '===== 3. 桌面可见窗口 =====' -ForegroundColor Cyan
Get-Process | Where-Object { $_.MainWindowTitle } | Select-Object -First 15 | ForEach-Object {
    Write-Host ('  ' + $_.ProcessName.PadRight(22) + ' | ' + $_.MainWindowTitle)
}

Write-Host ''
Write-Host '===== 4. 关键状态复核 =====' -ForegroundColor Cyan
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(22) + ': ' + $v) }
Get-PnpDevice -Class Display | ForEach-Object { KV ('显卡 ' + $_.Status) $_.FriendlyName }
$kid = (Get-PnpDeviceProperty -InstanceId 'ROOT\BasicDisplay\0000' -KeyName 'DEVPKEY_Device_Children').Data
KV 'BasicDisplay 挂屏' ($(if ($kid) { '有（异常）' } else { '无（正常）' }))
$b = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightness
KV '亮度' ($(if ($b) { $b.CurrentBrightness.ToString() + '%  可调' } else { '不可用' }))
KV 'WB_KeepIGfx' ($(if (Get-ScheduledTask -TaskName 'WB_KeepIGfx') { '还在' } else { '已移除 ✓' }))
KV '开机耗时(6013)' ((Get-WinEvent -FilterHashtable @{LogName='System';Id=6013} -MaxEvents 1).Message)
