# 显示影响面确认（只读）：内屏归属 / 亮度 / 加速
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(20) + ': ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  显示影响面确认（只读）                      #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Sec '1. 三个监视器设备分别挂在谁下面'
Get-PnpDevice -Class Monitor | ForEach-Object {
    $par = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
    Write-Host ('  [' + $_.Status + '] ' + $_.FriendlyName) -ForegroundColor Yellow
    KV '    InstanceId' $_.InstanceId
    KV '    父设备' $par
}

Sec '2. 当前活动的显示适配器'
Get-PnpDevice -Class Display | ForEach-Object {
    KV ($_.Status + ' ' + $_.FriendlyName) ('Problem=' + $_.Problem + '  ' + $_.InstanceId)
}
Write-Host '  --- 哪个适配器有活动的显示输出（读 Control\Video）---'
$vid = 'HKLM:\SYSTEM\CurrentControlSet\Control\Video'
Get-ChildItem $vid | ForEach-Object {
    $g = $_.PSChildName
    Get-ChildItem $_.PSPath | ForEach-Object {
        $v = Get-ItemProperty $_.PSPath
        if ($v.'DriverDesc') {
            Write-Host ('    ' + $g.Substring(0, 8) + '...  \' + $_.PSChildName + '   ' + $v.'DriverDesc')
        }
    }
}

Sec '3. 亮度：能不能调'
$b = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue
if ($b) { KV 'WMI 亮度' ('当前 ' + $b.CurrentBrightness + '%') } else { Write-Host '  WMI 亮度接口：不可用' -ForegroundColor Red }
$bm = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightnessMethods -ErrorAction SilentlyContinue
KV 'WMI 调节方法' ($(if ($bm) { '有' } else { '无' }))
Write-Host '  --- 电源方案里的显示亮度设置 ---'
$q = powercfg /q SCHEME_CURRENT SUB_VIDEO 2>&1 | Out-String
$lines = $q -split "`r?`n"
$cur = ''
foreach ($l in $lines) {
    if ($l -match 'GUID 别名|GUID Alias') { $cur = $l.Trim() }
    if ($l -match '当前交流电源设置索引|Current AC Power Setting Index') { Write-Host ('    ' + $cur) ; Write-Host ('      ' + $l.Trim()) }
    if ($l -match '当前直流电源设置索引|Current DC Power Setting Index') { Write-Host ('      ' + $l.Trim()) }
}
Write-Host '  --- 有没有显示器亮度这个设置项 ---'
$hasB = (powercfg /q SCHEME_CURRENT SUB_VIDEO 2>&1 | Out-String) -match 'VIDEOIDLE|亮度|brightness'
KV '电源方案含亮度项' ($(if ($hasB) { '是' } else { '否' }))
Write-Host '  --- 显卡驱动提供的亮度接口（ACPI）---'
$acpi = Get-PnpDevice | Where-Object { $_.InstanceId -like '*ACPI*' -and $_.FriendlyName -match '亮度|Brightness|显示|Video' }
if ($acpi) { $acpi | ForEach-Object { KV ('  ' + $_.Status) ($_.FriendlyName + '  ' + $_.InstanceId) } } else { Write-Host '    没找到 ACPI 亮度设备' }

Sec '4. 桌面合成与加速'
KV 'dwm.exe' (@(Get-Process dwm -ErrorAction SilentlyContinue).Count.ToString() + ' 个进程')
KV '主题' ((Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Themes').CurrentTheme)
Write-Host '  --- DirectX 能力（读注册表，不跑 dxdiag）---'
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\DirectX' | Select-Object Version, SDKVersion | Format-List

Sec '5. Intel 核显能否恢复（只读探测）'
$p = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$inst = Get-PnpDevice -InstanceId $p
KV 'Problem' ($inst.Problem.ToString() + '  ' + $inst.ProblemDescription)
KV 'Status' $inst.Status
Write-Host '  --- 该设备的安装日志（最近几条）---'
$log = 'C:\Windows\INF\setupapi.dev.log'
if (Test-Path $log) {
    $hit = Select-String -Path $log -Pattern 'DEV_0116' -SimpleMatch | Select-Object -Last 8
    if ($hit) { $hit | ForEach-Object { Write-Host ('    ' + $_.Line.Trim().Substring(0, [Math]::Min(140, $_.Line.Trim().Length))) } } else { Write-Host '    日志里没有 DEV_0116 的记录' }
}
Write-Host '  --- HP 原厂驱动包在不在 ---'
Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory | Where-Object { $_.Name -match 'igdlh|igfx|intel.*graphic|ki[0-9]+' } | ForEach-Object { KV '  DriverStore' $_.Name }

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  确认结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
