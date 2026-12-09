# 回滚到 AMD PowerXpress 原状（已知可用状态）
$ErrorActionPreference = 'SilentlyContinue'
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(22) + ': ' + $v) }
$INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659\0&10'
$AMD  = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'
$BK   = 'C:\更新改造\win10-tune\_backup\gpu_20260913_215955'
$ENUM = 'HKLM\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$CLS  = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  回滚到 AMD PowerXpress 原状                  #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Write-Host ''
Write-Host '--- 1) 恢复独显 ---' -ForegroundColor Cyan
Enable-PnpDevice -InstanceId $AMD -Confirm:$false
Start-Sleep -Seconds 6
KV 'AMD 独显' ((Get-PnpDevice -InstanceId $AMD).Status)

Write-Host '--- 2) 导入注册表备份（恢复 PX 链）---' -ForegroundColor Cyan
$regs = @(Get-ChildItem $BK -Filter '*.reg' | Sort-Object Name)
KV '备份文件数' $regs.Count
foreach ($f in $regs) {
    $o = (& reg.exe import $f.FullName 2>&1) -join ' '
    $ok = $o -match '成功|successfully'
    Write-Host ('    ' + $(if ($ok) { '[OK]  ' } else { '[?]   ' }) + $f.Name) -ForegroundColor $(if ($ok) { 'Green' } else { 'Yellow' })
}

Write-Host '--- 3) 移除保持任务 ---' -ForegroundColor Cyan
Unregister-ScheduledTask -TaskName 'WB_KeepIGfx' -Confirm:$false
KV 'WB_KeepIGfx' ($(if (Get-ScheduledTask -TaskName 'WB_KeepIGfx') { '还在' } else { '已移除' }))

Write-Host '--- 4) 复核注册表 ---' -ForegroundColor Cyan
KV 'Enum Service' (Get-ItemProperty -Path ('HKLM:\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10') -Name Service).Service
KV 'UserModeDriverName' (Get-ItemProperty -Path $CLS -Name UserModeDriverName).UserModeDriverName
KV 'OpenGLDriverName' (Get-ItemProperty -Path $CLS -Name OpenGLDriverName).OpenGLDriverName

Write-Host '--- 5) 重启两个显卡设备 ---' -ForegroundColor Cyan
& pnputil.exe /restart-device "$AMD" 2>&1 | Where-Object { $_ -match '成功|失败|已' } | ForEach-Object { Write-Host ('    ' + $_) }
Start-Sleep -Seconds 8
& pnputil.exe /restart-device "$INST" 2>&1 | Where-Object { $_ -match '成功|失败|已' } | ForEach-Object { Write-Host ('    ' + $_) }
Start-Sleep -Seconds 20

Write-Host '--- 6) 结果 ---' -ForegroundColor Cyan
$d = Get-PnpDevice -InstanceId $INST
$kid = (Get-PnpDeviceProperty -InstanceId 'ROOT\BasicDisplay\0000' -KeyName 'DEVPKEY_Device_Children').Data
KV 'Intel 核显' ($d.Status + ' / ' + $d.Problem)
KV 'igfx 服务' ((Get-Service igfx).Status)
KV 'BasicDisplay 挂屏' ($(if ($kid) { '有' } else { '无' }))
foreach ($m in (Get-PnpDevice -Class Monitor)) {
    $p = (Get-PnpDeviceProperty -InstanceId $m.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
    KV ('  ' + $m.Status) ($m.FriendlyName + '  <- ' + $(if ($p -like '*VEN_8086*') { 'Intel' } elseif ($p -like '*VEN_1002*') { 'AMD' } elseif ($p -like '*BasicDisplay*') { 'BasicDisplay' } else { '?' }))
}
Add-Type -AssemblyName System.Windows.Forms
KV '分辨率' ((([System.Windows.Forms.Screen]::PrimaryScreen).Bounds | ForEach-Object { $_.Width.ToString() + 'x' + $_.Height }) -join '')

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  回滚结束（可能需要重启一次才完全恢复）       #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
