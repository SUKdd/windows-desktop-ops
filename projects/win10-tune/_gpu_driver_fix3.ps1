# 修核显 · 第 3 步（决定性）：禁用独显让核显独立启动；失败则自动回滚 PX
$ErrorActionPreference = 'SilentlyContinue'
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(22) + ': ' + $v) }

$INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$AMD  = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'
$BK   = 'C:\更新改造\win10-tune\_backup\gpu_20260913_215955'

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  修核显 第3步：禁用独显 -> 核显独立启动        #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

function Health {
    $d = Get-PnpDevice -InstanceId $INST
    $svc = (Get-Service igfx).Status
    $bdKid = (Get-PnpDeviceProperty -InstanceId 'ROOT\BasicDisplay\0000' -KeyName 'DEVPKEY_Device_Children').Data
    $monPar = ''
    foreach ($m in (Get-PnpDevice -Class Monitor)) {
        $p = (Get-PnpDeviceProperty -InstanceId $m.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
        if ($p -like '*VEN_8086*') { $monPar = 'Intel' }
    }
    [pscustomobject]@{
        Status   = $d.Status
        Problem  = $d.Problem
        Igfx     = $svc
        BasicKid = $(if ($bdKid) { '有' } else { '无' })
        MonOn    = $monPar
    }
}
function Show($tag, $h) {
    Write-Host ('  [' + $tag + '] Intel=' + $h.Status + '/' + $h.Problem + '  igfx=' + $h.Igfx + '  BasicDisplay挂屏=' + $h.BasicKid + '  内屏在=' + $(if ($h.MonOn) { $h.MonOn } else { '无' })) -ForegroundColor Yellow
}

Write-Host ''
Write-Host '--- 动作前 ---'
$h0 = Health; Show 'BEFORE' $h0

# ---------------------------------------------------------- 1) 禁用独显
Write-Host ''
Write-Host '--- 1) 禁用 AMD 独显 ---' -ForegroundColor Cyan
Disable-PnpDevice -InstanceId $AMD -Confirm:$false
Start-Sleep -Seconds 6
KV 'AMD 独显' ((Get-PnpDevice -InstanceId $AMD).Status)

# ---------------------------------------------------------- 2) 重启核显
Write-Host ''
Write-Host '--- 2) 重启 Intel 核显 ---' -ForegroundColor Cyan
$r = & pnputil.exe /restart-device "$INST" 2>&1
$r | Where-Object { $_ -match '成功|失败|错误|error' } | ForEach-Object { Write-Host ('  ' + $_) }
Start-Sleep -Seconds 18

$h1 = Health; Show 'AFTER ' $h1

# ---------------------------------------------------------- 3) 判断
Write-Host ''
if ($h1.Status -eq 'OK' -and $h1.Igfx -eq 'Running' -and $h1.BasicKid -eq '无' -and $h1.MonOn -eq 'Intel') {
    Write-Host '  ★★★ 成功：核显独立工作，内屏回到核显，基本显示驱动已让位 ★★★' -ForegroundColor Green
    Write-Host '  独显保持禁用状态（省电 + 无 PX 开销）' -ForegroundColor Green
    Write-Host ''
    Write-Host '  再等 25 秒确认它不会自己掉回去...' -ForegroundColor Cyan
    Start-Sleep -Seconds 25
    $h2 = Health; Show 'STABLE' $h2
    if ($h2.Status -eq 'OK' -and $h2.Igfx -eq 'Running') {
        Write-Host '  ★★★ 稳定，没有回退 ★★★' -ForegroundColor Green
        & reg.exe export "HKLM\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10" 'C:\更新改造\win10-tune\_backup\gpu3_enum_intel.reg' /y | Out-Null
        & reg.exe export "HKLM\SYSTEM\CurrentControlSet\Enum\PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008" 'C:\更新改造\win10-tune\_backup\gpu3_enum_amd.reg' /y | Out-Null
        Write-Host '  已保存当前状态备份到 _backup\gpu3_*.reg' -ForegroundColor Green
    } else {
        Write-Host '  ✗ 又不稳定了，转入回滚' -ForegroundColor Red
        $h1 = $h2
    }
}

if (-not ($h1.Status -eq 'OK' -and $h1.Igfx -eq 'Running' -and $h1.BasicKid -eq '无' -and $h1.MonOn -eq 'Intel')) {
    Write-Host ''
    Write-Host '--- 3) 核显独立工作失败，回滚到 AMD PowerXpress 原状 ---' -ForegroundColor Red
    Write-Host '  3.1 恢复独显' -ForegroundColor Cyan
    Enable-PnpDevice -InstanceId $AMD -Confirm:$false
    Start-Sleep -Seconds 5
    KV 'AMD 独显' ((Get-PnpDevice -InstanceId $AMD).Status)

    Write-Host '  3.2 导入注册表备份（恢复 PX 链）' -ForegroundColor Cyan
    $regs = @(Get-ChildItem $BK -Filter '*.reg' | Sort-Object Name)
    KV '备份文件数' $regs.Count
    foreach ($f in $regs) {
        $o = & reg.exe import $f.FullName 2>&1
        $ok = ($o -join ' ') -match '成功|successfully'
        Write-Host ('    ' + $(if ($ok) { '[OK]  ' } else { '[?]   ' }) + $f.Name) -ForegroundColor $(if ($ok) { 'Green' } else { 'Yellow' })
    }

    Write-Host '  3.3 移除保持任务（不再需要）' -ForegroundColor Cyan
    Unregister-ScheduledTask -TaskName 'WB_KeepIGfx' -Confirm:$false
    KV 'WB_KeepIGfx' ($(if (Get-ScheduledTask -TaskName 'WB_KeepIGfx') { '还在' } else { '已移除' }))

    Write-Host '  3.4 重启两个显卡设备' -ForegroundColor Cyan
    & pnputil.exe /restart-device "$AMD" 2>&1 | Where-Object { $_ -match '成功|失败' } | ForEach-Object { Write-Host ('    ' + $_) }
    Start-Sleep -Seconds 8
    & pnputil.exe /restart-device "$INST" 2>&1 | Where-Object { $_ -match '成功|失败' } | ForEach-Object { Write-Host ('    ' + $_) }
    Start-Sleep -Seconds 20

    $h3 = Health; Show 'ROLLBACK' $h3
    if ($h3.BasicKid -eq '无' -or $h3.MonOn) {
        Write-Host '  ✓ 回滚后显示已回到正常路径' -ForegroundColor Green
    } else {
        Write-Host '  ! 回滚后内屏仍在 BasicDisplay，需要重启一次才会完全恢复' -ForegroundColor Yellow
    }
}

Write-Host ''
Write-Host '--- 最终状态 ---' -ForegroundColor Yellow
$hf = Health; Show 'FINAL' $hf
KV '分辨率' ((([System.Windows.Forms.Screen]::PrimaryScreen).Bounds | ForEach-Object { $_.Width.ToString() + 'x' + $_.Height }) -join '')
Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  第3步结束                                   #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
