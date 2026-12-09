# _why_reverted.ps1 —— 查清：本次开机 AMD 是怎么把核显抢回去的
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

function Emit([string]$s = '') { Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
$boot = $os.LastBootUpTime
Emit ('  本次开机 : ' + $boot)
Emit ('  现在     : ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

Head '1. ★ 事件 100 最新（看这次开机到底算多少秒）'
try {
    $e = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 1 -ErrorAction Stop
    [xml]$x = $e.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    Emit ('  时间: ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss'))
    foreach ($k in 'BootTime', 'BootSmssInitTime', 'Session1InitDuration', 'Session0InitDuration', 'BootDriverInitTime', 'BootDevicesInitTime', 'BootPnPInitDuration', 'BootExplorerInitTime', 'OtherLogonInitActivityDuration', 'BootPostBootTime', 'BootIsDegradation') {
        Emit ('    ' + $k.PadRight(32) + '= ' + $d[$k])
    }
    Emit ('  (改前基线 BootTime=171329 SmssInit=87714 S1Init=78525)')
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '2. ★ 本次开机 setupapi 里的设备安装动作（看 AMD 有没有重新装一遍）'
$log = 'C:\Windows\INF\setupapi.dev.log'
if (Test-Path $log) {
    $txt = Get-Content $log -ErrorAction SilentlyContinue
    Emit ('  日志共 ' + $txt.Count + ' 行')
    $cur = $null; $start = $null; $recs = New-Object System.Collections.ArrayList
    foreach ($l in $txt) {
        if ($l -match '^>>>\s+\[(?<h>.+?)\]\s*$') { $cur = $Matches['h']; $start = $null; continue }
        if ($cur -and $l -match 'Section start\s+(?<t>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})') {
            try { $start = [datetime]::ParseExact($Matches['t'], 'yyyy/MM/dd HH:mm:ss.fff', [System.Globalization.CultureInfo]::InvariantCulture) } catch { $start = $null }
            continue
        }
        if ($cur -and $l -match 'Section end\s+(?<t>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})') {
            if ($start) {
                try {
                    $end = [datetime]::ParseExact($Matches['t'], 'yyyy/MM/dd HH:mm:ss.fff', [System.Globalization.CultureInfo]::InvariantCulture)
                    [void]$recs.Add([pscustomobject]@{ Header = $cur; Start = $start; Sec = [math]::Round(($end - $start).TotalSeconds, 3) })
                } catch {}
            }
            $cur = $null; $start = $null
        }
    }
    Emit ('  共解析出 ' + $recs.Count + ' 个 Section')
    Sub ('本次开机之后的 Section（按时间）')
    $mine = $recs | Where-Object { $_.Start -ge $boot } | Sort-Object Start
    if ($mine) {
        foreach ($r in $mine) { Emit ('  ' + $r.Start.ToString('HH:mm:ss') + '  ' + ('{0,8:N3}s' -f $r.Sec) + '  ' + $r.Header) }
    } else { Emit '  (无)' }
} else { Emit '  setupapi.dev.log 不存在' }

Head '3. ★ 本次开机的 Kernel-PnP/Configuration 事件（设备配置/启动）'
try {
    $evs = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Configuration'; StartTime = $boot } -ErrorAction SilentlyContinue
    if ($evs) {
        Emit ('  共 ' + @($evs).Count + ' 条，只看含 8086 / 1002 / LGD 的：')
        foreach ($e in $evs) {
            $m = $e.Message -replace "`r`n", ' | '
            if ($m -match '8086|1002|LGD|DISPLAY') {
                if ($m.Length -gt 200) { $m = $m.Substring(0, 200) + '…' }
                Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + ' ' + $m)
            }
        }
    } else { Emit '  (无)' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '4. ★ 本次开机的设备安装事件（UserPnp / Kernel-PnP Device Install）'
foreach ($lg in 'Microsoft-Windows-UserPnp/DeviceInstall', 'Microsoft-Windows-Kernel-PnP/Device Configuration') {
    Sub $lg
    try {
        $evs = Get-WinEvent -FilterHashtable @{ LogName = $lg; StartTime = $boot } -ErrorAction SilentlyContinue
        if ($evs) {
            foreach ($e in $evs) {
                $m = $e.Message -replace "`r`n", ' | '
                if ($m.Length -gt 180) { $m = $m.Substring(0, 180) + '…' }
                Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + ' ' + $m)
            }
        } else { Emit '  (无)' }
    } catch { Emit ('  读不到: ' + $_.Exception.Message) }
}

Head '5. 现在实际加载了哪些显示相关内核模块'
foreach ($m in (Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'igfx|amdkmd|atikmd|monitor|Basic' })) {
    Emit ('  ' + $m.Name.PadRight(14) + $m.State.PadRight(10) + $m.StartMode.PadRight(10) + $m.PathName)
}

Head '6. 本次是不是走了快速启动（排除"抄近路"）'
try {
    $kb = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-Boot/Operational'; StartTime = $boot } -MaxEvents 12 -ErrorAction SilentlyContinue
    if ($kb) {
        foreach ($e in $kb) {
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 160) { $m = $m.Substring(0, 160) + '…' }
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + ' ' + $m)
        }
    } else { Emit '  (无)' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '完成'
