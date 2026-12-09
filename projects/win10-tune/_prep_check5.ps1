# 追查：内屏何时掉到 BasicDisplay（只读）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(22) + ': ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  追查内屏何时掉到 BasicDisplay（只读）        #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Sec '1. 今天 21:30 以后的显示相关系统事件'
$since = (Get-Date).Date.AddHours(21).AddMinutes(30)
Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -ErrorAction SilentlyContinue |
Where-Object { $_.ProviderName -match 'Display|Kernel-PnP|DriverFrameworks|WER|PnP|Video|Graphics|Kernel-EventTracing' -or $_.Message -match 'igfx|igdlh|HD Graphics|显示|显卡|驱动' } |
Sort-Object TimeCreated |
ForEach-Object {
    $m = ($_.Message -replace "`r?`n", ' ')
    Write-Host ('  ' + $_.TimeCreated.ToString('HH:mm:ss') + '  [' + $_.ProviderName + '] id=' + $_.Id) -ForegroundColor Yellow
    Write-Host ('      ' + $m.Substring(0, [Math]::Min(180, $m.Length)))
}

Sec '2. Windows 今天装了什么更新'
Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WindowsUpdateClient' } -MaxEvents 20 -ErrorAction SilentlyContinue |
Where-Object { $_.TimeCreated -gt (Get-Date).Date } |
ForEach-Object {
    $m = ($_.Message -replace "`r?`n", ' ')
    Write-Host ('  ' + $_.TimeCreated.ToString('HH:mm:ss') + '  id=' + $_.Id + '  ' + $m.Substring(0, [Math]::Min(160, $m.Length)))
}

Sec '3. 今天 DriverStore 有没有新驱动落地'
$ds = 'C:\Windows\System32\DriverStore\FileRepository'
Get-ChildItem $ds -Directory | Where-Object { $_.LastWriteTime -gt (Get-Date).Date } |
Sort-Object LastWriteTime |
ForEach-Object { Write-Host ('  ' + $_.LastWriteTime.ToString('HH:mm:ss') + '  ' + $_.Name) }

Sec '4. setupapi 日志：22:00 以后的设备安装动作'
$log = 'C:\Windows\INF\setupapi.dev.log'
if (Test-Path $log) {
    $lines = Get-Content $log -Tail 400
    $show = $false
    foreach ($l in $lines) {
        if ($l -match '22:0[0-9]:|22:[1-5][0-9]:') { $show = $true }
        if ($show -and ($l -match 'Device Install|Install Device|Configure Device|Starting device|Device install|error|失败|Section start|Section end|>>>  \[')) {
            Write-Host ('  ' + $l.Trim().Substring(0, [Math]::Min(150, $l.Trim().Length)))
        }
    }
}

Sec '5. Intel 设备的关键属性'
$p = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659\0&10'
foreach ($k in @('DEVPKEY_Device_ProblemCode', 'DEVPKEY_Device_ProblemStatus', 'DEVPKEY_Device_InstallState', 'DEVPKEY_Device_DriverVersion', 'DEVPKEY_Device_DriverProvider', 'DEVPKEY_Device_DriverInfPath', 'DEVPKEY_Device_LastArrivalDate', 'DEVPKEY_Device_LastRemovalDate')) {
    $v = (Get-PnpDeviceProperty -InstanceId $p -KeyName $k -ErrorAction SilentlyContinue).Data
    KV $k $v
}

Sec '6. 现在屏幕长什么样（间接判断）'
Add-Type -AssemblyName System.Windows.Forms
$b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
KV '分辨率' ($b.Width.ToString() + ' x ' + $b.Height.ToString())
KV '色深' ([System.Windows.Forms.Screen]::PrimaryScreen.BitsPerPixel.ToString() + ' 位')
KV '所有屏幕' (( [System.Windows.Forms.Screen]::AllScreens | ForEach-Object { $_.DeviceName + ' ' + $_.Bounds.Width + 'x' + $_.Bounds.Height } ) -join ' | ')

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  追查结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
