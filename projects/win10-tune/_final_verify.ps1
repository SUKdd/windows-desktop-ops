# _final_verify.ps1 —— 第二次重启后的最终复验
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

function Emit([string]$s = '') { Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
$boot = $os.LastBootUpTime
Emit ('  现在     : ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Emit ('  本次开机 : ' + $boot)
Emit ('  已运行   : ' + [math]::Round(((Get-Date) - $boot).TotalSeconds) + ' 秒')

Head '1. ★★ 开机耗时三代对比（事件 100）'
Emit '  [改前] 2026-09-13 12:05:42  BootTime=171329  SmssInit=87714  S1Init=78525'
Emit '  [第一次] 2026-09-13 22:14:37  BootTime= 49669  SmssInit= 5726  S1Init=  337'
Emit ''
try {
    $e = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 1 -ErrorAction Stop
    [xml]$x = $e.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    Emit ('  [本次] ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'))
    foreach ($k in 'BootTime', 'BootSmssInitTime', 'Session1InitDuration', 'Session0InitDuration', 'BootDriverInitTime', 'BootDevicesInitTime', 'BootPnPInitDuration', 'BootExplorerInitTime', 'OtherLogonInitActivityDuration', 'BootPostBootTime', 'BootIsDegradation') {
        Emit ('      ' + $k.PadRight(32) + '= ' + $d[$k])
    }
} catch { Emit ('  本次事件 100 还没写盘: ' + $_.Exception.Message) }

Head '2. ★ 事件 6013（开机到事件日志服务的秒数）'
try {
    $e13 = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 6013 } -MaxEvents 6 -ErrorAction Stop
    foreach ($e in $e13) { Emit ('  [' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + '] ' + ($e.Message -replace "`r`n", ' ')) }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '3. ★★ 绑定是否守住了'
$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$enumKey  = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST
$classKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
Emit ('  Enum\Service       = ' + (Get-ItemProperty $enumKey -Name Service -ErrorAction SilentlyContinue).Service + '    (期望 igfx)')
$c = Get-ItemProperty $classKey -ErrorAction SilentlyContinue
Emit ('  UserModeDriverName = ' + $c.UserModeDriverName + '    (期望 igdumd64...)')
Emit ('    (...Save)        = ' + $c.UserModeDriverNameSave + '    (期望空)')
Emit ('  OpenGLDriverName   = ' + $c.OpenGLDriverName)
$d = Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue
if ($d) { Emit ('  设备 Status=' + $d.Status + '  Problem=' + $d.Problem) }

Head '4. ★ WB_KeepIGfx 任务状态与修正日志'
$info = Get-ScheduledTask -TaskName 'WB_KeepIGfx' -ErrorAction SilentlyContinue
if ($info) {
    Emit ('  任务状态 : ' + $info.State)
    $ir = Get-ScheduledTask -TaskName 'WB_KeepIGfx' | Get-ScheduledTaskInfo
    Emit ('  上次运行 : ' + $ir.LastRunTime + '   结果码 = ' + $ir.LastTaskResult + '  (0=成功)')
    Emit ('  下次运行 : ' + $ir.NextRunTime)
} else { Emit '  !! 任务不存在' }
Sub '修正日志（尾部 15 行）'
$lg = 'C:\更新改造\win10-tune\_logs\keep_igfx.log'
if (Test-Path $lg) { Get-Content $lg -Tail 15 | ForEach-Object { Emit ('  ' + $_) } } else { Emit '  (无日志 —— 说明开机后无需修正，绑定一直是 igfx)' }

Head '5. 本次开机的 Driver Watchdog 事件'
try {
    $evs = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Driver Watchdog'; StartTime = $boot } -ErrorAction SilentlyContinue
    if ($evs) {
        foreach ($e in $evs) { Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + '  ' + ($e.Message -replace "`r`n", ' | ')) }
    } else { Emit '  ★ 本次开机零条 —— 没有 10 秒以上的驱动长耗时' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '6. 分辨率与服务'
try {
    Add-Type -AssemblyName System.Windows.Forms -ErrorAction SilentlyContinue
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    Emit ('  主屏分辨率 : ' + $b.Width + ' x ' + $b.Height)
} catch {}
foreach ($n in 'igfx', 'amdkmdap', 'amdkmdag', 'monitor') {
    $s = Get-Service -Name $n -ErrorAction SilentlyContinue
    Emit ('  ' + $n.PadRight(12) + $(if ($s) { $s.Status } else { '不存在' }))
}

Head '7. 本次开机严重错误（前 10 条）'
try {
    $se = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Level = 1, 2; StartTime = $boot } -MaxEvents 10 -ErrorAction SilentlyContinue
    if ($se) {
        foreach ($e in $se) {
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 120) { $m = $m.Substring(0, 120) + '…' }
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] ' + $e.ProviderName + ' id=' + $e.Id + ' | ' + $m)
        }
    } else { Emit '  (无)' }
} catch {}

Head '完成'
