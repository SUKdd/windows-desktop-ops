# 修核显 · 第 1 步：备份 + 重启设备（最轻的动作）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(20) + ': ' + $v) }

$INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$ENUM = 'HKLM\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$CLS  = 'HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
$VID  = 'HKLM\SYSTEM\CurrentControlSet\Control\Video'

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  修核显 第1步：备份 + 重启设备                #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

# ---------------------------------------------------------- 状态快照函数
function Snap($tag) {
    Write-Host ('  --- ' + $tag + ' ---') -ForegroundColor Yellow
    $d = Get-PnpDevice -InstanceId $INST
    KV '  Intel 核显' ($d.Status + '  Problem=' + $d.Problem)
    KV '  igfx 服务' ((Get-Service igfx).Status)
    $bd = Get-PnpDevice -InstanceId 'ROOT\BasicDisplay\0000'
    $kid = (Get-PnpDeviceProperty -InstanceId $bd.InstanceId -KeyName 'DEVPKEY_Device_Children').Data
    KV '  BasicDisplay 子设备' ($(if ($kid) { ($kid -join ' | ') } else { '（无）' }))
    KV '  分辨率' ((([System.Windows.Forms.Screen]::PrimaryScreen).Bounds | ForEach-Object { $_.Width.ToString() + 'x' + $_.Height }) -join '')
}
Add-Type -AssemblyName System.Windows.Forms

Sec '0. 动手前状态'
Snap 'BEFORE'

# ---------------------------------------------------------- 备份
Sec '1. 备份注册表'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$bk = 'C:\更新改造\win10-tune\_backup\gpu2_' + $stamp
New-Item -ItemType Directory -Force -Path $bk | Out-Null
KV '备份目录' $bk
$jobs = @(
    @{ f = '01_enum_intel.reg'; k = $ENUM },
    @{ f = '02_class_display.reg'; k = $CLS },
    @{ f = '03_control_video.reg'; k = $VID }
)
foreach ($j in $jobs) {
    $out = & reg.exe export $j.k (Join-Path $bk $j.f) /y 2>&1
    $ok = Test-Path (Join-Path $bk $j.f)
    Write-Host ('  ' + $(if ($ok) { '[OK]  ' } else { '[失败]' }) + ' ' + $j.f) -ForegroundColor $(if ($ok) { 'Green' } else { 'Red' })
}
KV '备份文件数' (@(Get-ChildItem $bk -File).Count)

# ---------------------------------------------------------- 动作
Sec '2. 重启核显设备（pnputil /restart-device）'
$r = & pnputil.exe /restart-device "$INST" 2>&1
$r | ForEach-Object { Write-Host ('  ' + $_) }

Write-Host '  等待 20 秒让设备完成启动...'
Start-Sleep -Seconds 20

Sec '3. 结果'
Snap 'AFTER'

Sec '4. 驱动绑定复核'
KV 'Service' (Get-ItemProperty -Path ('HKLM:\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10') -Name Service).Service
KV 'UserModeDriverName' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001' -Name UserModeDriverName).UserModeDriverName
KV 'Save 残留' (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001' -Name UserModeDriverNameSave).UserModeDriverNameSave

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  第1步结束                                   #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
