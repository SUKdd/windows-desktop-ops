# _after_gpu_fix.ps1 —— 重启后的复验：绑定是否守住 + 开机时间是否真的降了
# 注意：绝对不用 Win32_VideoController（显示栈过渡态会永久挂住）

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$OUTDIR = 'C:\更新改造\win10-tune\_reports'
if (-not (Test-Path $OUTDIR)) { New-Item -ItemType Directory -Path $OUTDIR -Force | Out-Null }
$OUT = Join-Path $OUTDIR 'after_gpu_fix.txt'

$lines = New-Object System.Collections.ArrayList
function Emit([string]$s = '') { [void]$lines.Add([string]$s); Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$kI  = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST
$ck1 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'

Head '0. 基本信息'
Emit ('  主机名   : ' + $env:COMPUTERNAME)
Emit ('  当前时间 : ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Emit ('  本次开机 : ' + (Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue).LastBootUpTime)

Head '1. ★★ 开机耗时对比（事件 100）'
Emit '  改前基线: 2026-09-13 12:05:42  BootTime=171329  SmssInit=87714  S1Init=78525'
Emit ''
try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 6 -ErrorAction Stop
    $i = 0
    foreach ($e in $ev) {
        $i++
        [xml]$x = $e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
        $tag = '     '
        if ($i -eq 1) { $tag = ' ★最新 ' }
        Emit ($tag + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'))
        Emit ('          BootTime              = ' + $d['BootTime'])
        Emit ('          BootSmssInitTime      = ' + $d['BootSmssInitTime'])
        Emit ('          Session1InitDuration  = ' + $d['Session1InitDuration'])
        Emit ('          Session0InitDuration  = ' + $d['Session0InitDuration'])
        Emit ('          BootDriverInitTime    = ' + $d['BootDriverInitTime'])
        Emit ('          BootDevicesInitTime   = ' + $d['BootDevicesInitTime'])
        Emit ('          BootPnPInitDuration   = ' + $d['BootPnPInitDuration'])
        Emit ('          BootExplorerInitTime  = ' + $d['BootExplorerInitTime'])
        Emit ('          OtherLogonInitActivityDuration = ' + $d['OtherLogonInitActivityDuration'])
        Emit ('          BootPostBootTime      = ' + $d['BootPostBootTime'])
        Emit ('          BootIsDegradation     = ' + $d['BootIsDegradation'] + '   BootIsRootCauseIdentified = ' + $d['BootIsRootCauseIdentified'])
        Emit ''
    }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '2. ★ 绑定是否守住了（核心）'
if (Test-Path $kI) {
    $p = Get-ItemProperty $kI -ErrorAction SilentlyContinue
    Emit ('  Enum Service     = ' + $p.Service + '        (期望 igfx)')
    Emit ('  Enum Driver      = ' + $p.Driver)
    Emit ('  Enum ConfigFlags = ' + $p.ConfigFlags)
    Emit ('  Enum DeviceDesc  = ' + $p.DeviceDesc)
} else { Emit '  !! Enum 键不存在' }
$c = Get-ItemProperty $ck1 -ErrorAction SilentlyContinue
Emit ('  类键 InfPath             = ' + $c.InfPath)
Emit ('  类键 UserModeDriverName  = ' + $c.UserModeDriverName + '   (期望 igdumd64...)')
Emit ('  类键   (...Save)         = ' + $c.UserModeDriverNameSave + '   (期望空)')
Emit ('  类键 OpenGLDriverName    = ' + $c.OpenGLDriverName)

Head '3. 设备状态'
$d = Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue
if ($d) {
    Emit ('  Status             = ' + $d.Status + '        (改前是 Degraded，期望 OK)')
    Emit ('  Problem            = ' + $d.Problem)
    Emit ('  ProblemDescription = ' + $d.ProblemDescription)
    Emit ('  Present            = ' + $d.Present)
}
Sub '两块显卡'
Get-PnpDevice -Class Display -ErrorAction SilentlyContinue | ForEach-Object {
    Emit ('  [' + $_.Status + '] ' + $_.FriendlyName + '   ' + $_.InstanceId)
}
Sub '监视器'
Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | ForEach-Object {
    Emit ('  [' + $_.Status + '] ' + $_.InstanceId)
}

Head '4. 服务状态'
foreach ($n in 'igfx', 'amdkmdap', 'amdkmdag', 'monitor', 'BasicDisplay', 'BasicRender') {
    $s = Get-Service -Name $n -ErrorAction SilentlyContinue
    if ($s) { Emit ('  ' + $n.PadRight(14) + $s.Status) } else { Emit ('  ' + $n.PadRight(14) + '不存在') }
}

Head '5. ★ 分辨率（不用 WMI）'
try {
    Add-Type -AssemblyName System.Windows.Forms -ErrorAction SilentlyContinue
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    Emit ('  主屏分辨率 : ' + $b.Width + ' x ' + $b.Height + '   (改后未重启时是 1024x768)')
    Emit ('  显示器数量 : ' + [System.Windows.Forms.Screen]::AllScreens.Count)
} catch { Emit ('  读不到: ' + $_.Exception.Message) }

Head '6. ★ 本次开机有没有新的 Driver Watchdog 长耗时事件'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue).LastBootUpTime
    $evs = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Driver Watchdog'; StartTime = $boot } -ErrorAction SilentlyContinue
    if ($evs) {
        Emit ('  本次开机共 ' + @($evs).Count + ' 条：')
        foreach ($e in $evs) {
            $m = $e.Message -replace "`r`n", ' | '
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + '  ' + $m)
        }
    } else {
        Emit '  ★ 本次开机零条 —— 没有 10 秒以上的驱动长耗时了'
    }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '7. 本次开机 System 日志的严重错误（前 20 条）'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue).LastBootUpTime
    $se = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Level = 1, 2; StartTime = $boot } -MaxEvents 20 -ErrorAction SilentlyContinue
    if ($se) {
        foreach ($e in $se) {
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 130) { $m = $m.Substring(0, 130) + '…' }
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] ' + $e.ProviderName + ' id=' + $e.Id + ' | ' + $m)
        }
    } else { Emit '  (无)' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '8. 本次开机耗时（System 事件 6013 或 12）'
try {
    $boot = (Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue).LastBootUpTime
    $e6013 = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 6013; StartTime = $boot } -MaxEvents 1 -ErrorAction SilentlyContinue
    if ($e6013) { Emit ('  事件6013: ' + ($e6013.Message -replace "`r`n", ' ')) } else { Emit '  没读到 6013' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '完成'
$lines | Out-File -FilePath $OUT -Encoding UTF8
Emit ('输出已存: ' + $OUT)
