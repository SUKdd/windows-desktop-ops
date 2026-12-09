# 决定性确认：内屏到底由谁驱动（只读）
$ErrorActionPreference = 'SilentlyContinue'
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(24) + ': ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  内屏由谁驱动：决定性确认（只读）            #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Write-Host ''
Write-Host '===== 1. BasicDisplay 根设备的状态 =====' -ForegroundColor Cyan
$bd = Get-PnpDevice -InstanceId 'ROOT\BasicDisplay\0000'
if ($bd) {
    KV '状态' ($bd.Status + '  Problem=' + $bd.Problem)
    KV 'FriendlyName' $bd.FriendlyName
    KV 'Class' $bd.Class
    KV '是否有子设备' ((Get-PnpDeviceProperty -InstanceId $bd.InstanceId -KeyName 'DEVPKEY_Device_Children').Data -join ' | ')
} else { Write-Host '  ROOT\BasicDisplay\0000 不存在' }

Write-Host ''
Write-Host '===== 2. 两个显卡各自的子设备 =====' -ForegroundColor Cyan
foreach ($g in @(
        @{ n = 'Intel HD 3000'; i = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10' },
        @{ n = 'AMD HD 7400M';  i = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008' })) {
    $c = (Get-PnpDeviceProperty -InstanceId $g.i -KeyName 'DEVPKEY_Device_Children').Data
    KV ($g.n + ' 子设备') ($(if ($c) { ($c -join ' | ') } else { '（无）' }))
}

Write-Host ''
Write-Host '===== 3. 当前生效的显示配置（GraphicsDrivers）=====' -ForegroundColor Cyan
$cfg = 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Configuration'
Get-ChildItem $cfg | ForEach-Object {
    $top = $_
    Get-ChildItem $top.PSPath | ForEach-Object {
        $v = Get-ItemProperty $_.PSPath
        if ($v.PrimSurfSize) {
            $sz = ($v.PrimSurfSize -split ',')[0]
            Write-Host ('  ' + $top.PSChildName + ' \ ' + $_.PSChildName) -ForegroundColor Yellow
            KV '    分辨率' $sz
            KV '    刷新率' $v.VSyncFreqDivider
            KV '    GPU' $v.GpuName
        }
    }
}
Write-Host '  --- Connectivity ---'
$con = 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Connectivity'
Get-ChildItem $con | ForEach-Object {
    Get-ChildItem $_.PSPath | ForEach-Object {
        $v = Get-ItemProperty $_.PSPath
        Write-Host ('  ' + $_.PSChildName + '   ' + $v.'Monitor' + '   ' + $v.'GpuName')
    }
}

Write-Host ''
Write-Host '===== 4. 显卡驱动状态（服务）=====' -ForegroundColor Cyan
foreach ($s in @('igfx', 'amdkmdap', 'atikmdag', 'BasicDisplay', 'BasicRender', 'dxgkrnl')) {
    $sv = Get-Service $s
    if ($sv) { KV $s ($sv.Status.ToString() + '  / 启动类型 ' + $sv.StartType) } else { KV $s '（服务不存在）' }
}

Write-Host ''
Write-Host '===== 5. 从驱动角度判断加速能力 =====' -ForegroundColor Cyan
$d3d = Get-ChildItem 'C:\Windows\System32' -Filter 'd3d*.dll' | Measure-Object
KV 'd3d 运行库文件数' $d3d.Count
$wddm = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
KV 'GraphicsDrivers 版本' $wddm.'DriverVersion'
$ugd = Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory | Where-Object { $_.Name -match 'basicdisplay|basicrender' } | ForEach-Object { $_.Name }
KV 'BasicDisplay 驱动包' ($(if ($ugd) { $ugd -join ', ' } else { '（无）' }))

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  确认结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
