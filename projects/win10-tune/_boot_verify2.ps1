# _boot_verify2.ps1 —— 拿本次开机的事件 100 + 6013 历史，确认 78 秒是否还在开机路径里
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

function Emit([string]$s = '') { Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }

$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
Emit ('  现在      : ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Emit ('  本次开机  : ' + $os.LastBootUpTime)
Emit ('  已运行    : ' + [math]::Round(((Get-Date) - $os.LastBootUpTime).TotalSeconds) + ' 秒')

Head '1. ★★ 事件 100 全量（最近 5 次，最新在最前）'
try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 5 -ErrorAction Stop
    foreach ($e in $ev) {
        [xml]$x = $e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
        Emit ''
        Emit ('  === ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + ' ===')
        Emit ('    BootTime                        = ' + $d['BootTime'])
        Emit ('    BootSmssInitTime                = ' + $d['BootSmssInitTime'])
        Emit ('    Session1InitDuration            = ' + $d['Session1InitDuration'])
        Emit ('    Session0InitDuration            = ' + $d['Session0InitDuration'])
        Emit ('    BootDriverInitTime              = ' + $d['BootDriverInitTime'])
        Emit ('    BootDevicesInitTime             = ' + $d['BootDevicesInitTime'])
        Emit ('    BootPnPInitDuration             = ' + $d['BootPnPInitDuration'])
        Emit ('    BootExplorerInitTime            = ' + $d['BootExplorerInitTime'])
        Emit ('    OtherLogonInitActivityDuration  = ' + $d['OtherLogonInitActivityDuration'])
        Emit ('    BootPostBootTime                = ' + $d['BootPostBootTime'])
        Emit ('    BootIsDegradation               = ' + $d['BootIsDegradation'])
    }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '2. ★ 事件 6013 历史（= 开机到事件日志服务启动的秒数，越小越好）'
try {
    $e13 = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Id = 6013 } -MaxEvents 10 -ErrorAction Stop
    foreach ($e in $e13) {
        Emit ('  [' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + '] ' + ($e.Message -replace "`r`n", ' '))
    }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '3. 本次开机的 Driver Watchdog 事件（带时间轴）'
try {
    $evs = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Driver Watchdog'; StartTime = $os.LastBootUpTime } -ErrorAction SilentlyContinue
    if ($evs) {
        foreach ($e in $evs) {
            $m = $e.Message -replace "`r`n", ' | '
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + '  ' + $m)
        }
    } else { Emit '  (无)' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '4. 本次开机各日志的首条事件时间（看引导期到底花了多久）'
$boot = $os.LastBootUpTime
foreach ($lg in 'System', 'Microsoft-Windows-Kernel-Boot/Operational', 'Microsoft-Windows-Kernel-PnP/Configuration') {
    try {
        $e = Get-WinEvent -FilterHashtable @{ LogName = $lg; StartTime = $boot } -MaxEvents 1 -Oldest -ErrorAction Stop
        $delta = [math]::Round(($e.TimeCreated - $boot).TotalSeconds, 1)
        Emit ('  ' + $lg.PadRight(46) + '首条 +' + $delta + 's  (' + $e.TimeCreated.ToString('HH:mm:ss') + ')')
    } catch { Emit ('  ' + $lg.PadRight(46) + '(读不到)') }
}

Head '5. 绑定现状'
$kI = 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
if (Test-Path $kI) { Emit ('  Service = ' + (Get-ItemProperty $kI -ErrorAction SilentlyContinue).Service) }
$ck1 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
$c = Get-ItemProperty $ck1 -ErrorAction SilentlyContinue
Emit ('  UserModeDriverName     = ' + $c.UserModeDriverName)
Emit ('    (...Save)            = ' + $c.UserModeDriverNameSave)
Emit ('  OpenGLDriverName       = ' + $c.OpenGLDriverName)
Emit ('  OpenGLDynamicPX        = ' + $c.OpenGLDynamicPX)
Emit ('  ProxyLDA_Support       = ' + $c.ProxyLDA_Support)

Head '完成'
