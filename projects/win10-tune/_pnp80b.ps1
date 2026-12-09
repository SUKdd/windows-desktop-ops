# =====================================================================
#  _pnp80b.ps1 —— 追查那 80 秒（v2：修掉 h 别名冲突）
#  思路：Windows 在两条独立路径上都量出 ~80 秒（Session1InitDuration /
#        DriverInitDuration）。已知有两台 PCI 设备处于 CM_PROB_FAILED_INSTALL
#        (0x1c)：Realtek 读卡器 10EC:5209、Intel MEI 8086:1C3A。
#        "安装失败"在启动时是要等超时的 —— 本脚本去日志里把那个超时量出来。
#  全程只读，不改任何东西。
#
#  注意：函数名不要用单字母 —— 'h' 是 PowerShell 内置别名(Get-History)，
#        别名优先级高于函数，会导致 function H 永远不被调用。
# =====================================================================
[CmdletBinding()]
param([string]$Report = 'C:\更新改造\win10-tune\_reports\pnp80.txt')

$ErrorActionPreference = 'Continue'
Remove-Item Alias:H -Force -ErrorAction SilentlyContinue

$lines = New-Object System.Collections.Generic.List[string]
function Emit([string]$s = '') { $lines.Add($s); Write-Output $s }
function Head([string]$t) {
    Emit ''
    Emit ('=' * 78)
    Emit ('  ' + $t)
    Emit ('=' * 78)
}
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

Emit ('# _pnp80b.ps1   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Emit ('# 计算机: ' + $env:COMPUTERNAME)

# ---------------------------------------------------------------------
Head '1. 当前非 OK 的设备（PnP 视角）'
try {
    $all = @(Get-PnpDevice -ErrorAction Stop)
    $bad = @($all | Where-Object { $_.Status -ne 'OK' })
    Emit ("  设备总数 {0}，非 OK {1} 个" -f $all.Count, $bad.Count)
    foreach ($d in ($bad | Sort-Object Status, Class, FriendlyName)) {
        Emit ''
        Emit ("  [{0,-12}] {1,-20} {2}" -f $d.Status, $d.Class, $d.FriendlyName)
        Emit ("      InstanceId : {0}" -f $d.InstanceId)
        Emit ("      Problem    : {0} = {1}" -f $d.Problem, $d.ProblemDescription)
        Emit ("      ClassGuid  : {0}" -f $d.ClassGuid)
        foreach ($kn in @('DEVPKEY_Device_InstallDate',
                          'DEVPKEY_Device_LastArrivalDate',
                          'DEVPKEY_Device_DriverInfPath',
                          'DEVPKEY_Device_DriverVersion',
                          'DEVPKEY_Device_DriverProvider',
                          'DEVPKEY_Device_Service')) {
            try {
                $v = Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $kn -ErrorAction SilentlyContinue
                if ($v -and $null -ne $v.Data) { Emit ("      {0,-32}: {1}" -f $kn, $v.Data) }
            } catch {}
        }
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '2. setupapi 日志：设备安装耗时排行（关键证据）'
$infDir = Join-Path $env:SystemRoot 'INF'
foreach ($n in @('setupapi.dev.log', 'setupapi.offline.log', 'setupapi.app.log',
                 'setupapi.setup.log')) {
    $p = Join-Path $infDir $n
    if (Test-Path $p) {
        $fi = Get-Item $p
        Emit ("  {0,-24} {1,12:N0} B   改于 {2}" -f $n, $fi.Length, $fi.LastWriteTime)
    }
}
try {
    Get-ChildItem $infDir -Filter 'setupapi.dev.*.log' -ErrorAction SilentlyContinue |
        ForEach-Object { Emit ("  {0,-24} {1,12:N0} B   改于 {2}" -f $_.Name, $_.Length, $_.LastWriteTime) }
} catch {}

$devLog = Join-Path $infDir 'setupapi.dev.log'
if (Test-Path $devLog) {
    try {
        $txt = @(Get-Content $devLog -ErrorAction SilentlyContinue)
        Emit ("  setupapi.dev.log 共 {0:N0} 行" -f $txt.Count)

        $recs = New-Object System.Collections.Generic.List[object]
        $cur = $null; $start = $null
        foreach ($l in $txt) {
            if ($l -match '^>>>\s+\[(?<h>.+?)\]\s*$') {
                $cur = $Matches['h']; $start = $null; continue
            }
            if ($cur -and $l -match 'Section start\s+(?<t>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})') {
                try {
                    $start = [datetime]::ParseExact($Matches['t'], 'yyyy/MM/dd HH:mm:ss.fff',
                             [System.Globalization.CultureInfo]::InvariantCulture)
                } catch { $start = $null }
                continue
            }
            if ($cur -and $l -match 'Section end\s+(?<t>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})') {
                $end = $null
                try {
                    $end = [datetime]::ParseExact($Matches['t'], 'yyyy/MM/dd HH:mm:ss.fff',
                           [System.Globalization.CultureInfo]::InvariantCulture)
                } catch {}
                if ($start -and $end) {
                    $recs.Add([pscustomobject]@{
                        Header = $cur; Start = $start
                        Sec = [math]::Round(($end - $start).TotalSeconds, 3)
                    })
                }
                $cur = $null; $start = $null; continue
            }
        }
        Emit ("  解析出 {0} 个带起止时间的 Section" -f $recs.Count)

        Sub '耗时最长的 30 个 Section'
        foreach ($r in ($recs | Sort-Object Sec -Descending | Select-Object -First 30)) {
            $flag = if ($r.Sec -ge 10) { '   <<<<' } else { '' }
            Emit ("  {0,9:N3}s  {1}  {2}{3}" -f $r.Sec, $r.Start.ToString('MM-dd HH:mm:ss'), $r.Header, $flag)
        }

        Sub '涉及 10EC / 5209 / 8086 / 1C3A 的 Section'
        $hit = @($recs | Where-Object { $_.Header -match '5209|1C3A|10EC|8086' })
        if ($hit.Count -eq 0) { Emit '  （没有）' }
        foreach ($r in ($hit | Sort-Object Sec -Descending | Select-Object -First 40)) {
            Emit ("  {0,9:N3}s  {1}  {2}" -f $r.Sec, $r.Start.ToString('MM-dd HH:mm:ss'), $r.Header)
        }

        Sub '最近 25 次"设备安装"类 Section（按时间倒序）'
        $di = @($recs | Where-Object { $_.Header -match 'Device Install' } |
                Sort-Object Start -Descending | Select-Object -First 25)
        if ($di.Count -eq 0) { Emit '  （没有）' }
        foreach ($r in $di) {
            Emit ("  {0}  {1,9:N3}s  {2}" -f $r.Start.ToString('MM-dd HH:mm:ss'), $r.Sec, $r.Header)
        }

        Sub '日志里单次耗时 >= 5 秒的所有 Section'
        $big = @($recs | Where-Object { $_.Sec -ge 5 } | Sort-Object Start)
        Emit ("  共 {0} 个" -f $big.Count)
        foreach ($r in $big) {
            Emit ("  {0}  {1,9:N3}s  {2}" -f $r.Start.ToString('yyyy-MM-dd HH:mm:ss'), $r.Sec, $r.Header)
        }
    } catch { Emit ('  解析失败: ' + $_.Exception.Message) }
} else {
    Emit '  没有 setupapi.dev.log'
}

# ---------------------------------------------------------------------
Head '3. 驱动搜索 / 设备安装策略（会不会跑去网上找驱动然后等超时）'
$regKeys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Device Metadata',
    'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeviceInstall\Settings',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DeviceInstall\Settings',
    'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceInstallation',
    'HKLM:\SYSTEM\CurrentControlSet\Control\PnP'
)
foreach ($k in $regKeys) {
    Emit ''
    Emit ('  [' + $k + ']')
    if (-not (Test-Path $k)) { Emit '      (不存在)'; continue }
    try {
        $it = Get-Item $k
        $any = $false
        foreach ($n in $it.GetValueNames()) {
            $v = $it.GetValue($n)
            if ($v -is [array]) { $v = ($v -join ', ') }
            Emit ("      {0,-36} = {1}" -f $n, $v); $any = $true
        }
        foreach ($sk in $it.GetSubKeyNames()) { Emit ("      <子键> {0}" -f $sk) }
        if (-not $any) { Emit '      (无值)' }
    } catch { Emit ('      读取失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '4. 超时类设置'
$svcKeys = @('Disk', 'storahci', 'storport', 'atapi', 'cdrom', 'sdbus', 'sdstor',
             'pci', 'ACPI', 'usbhub', 'USBHUB3', 'rtspstor', 'RTSPER', 'rtl8192ce')
foreach ($s in ($svcKeys | Select-Object -Unique)) {
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $s
    if (-not (Test-Path $k)) { Emit ("  {0,-12} : (不存在)" -f $s); continue }
    try {
        $it = Get-Item $k
        $bits = @()
        foreach ($n in @('Start', 'Type', 'ErrorControl', 'Group', 'ImagePath',
                         'TimeOutValue', 'Tag', 'DisplayName')) {
            $v = $it.GetValue($n)
            if ($null -ne $v) { $bits += ('{0}={1}' -f $n, $v) }
        }
        Emit ("  {0,-12} : {1}" -f $s, ($bits -join '  '))
    } catch { Emit ("  {0,-12} : 读取失败 {1}" -f $s, $_.Exception.Message) }
}
foreach ($nm in @('ServicesPipeTimeout', 'WaitToKillServiceTimeout', 'WaitToKillAppTimeout')) {
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Control\' + $nm
    if (Test-Path $k) {
        try { Emit ("  {0,-28} = {1}" -f $nm, (Get-Item $k).GetValue('')) } catch {}
    } else { Emit ("  {0,-28} : 未设置" -f $nm) }
}
foreach ($nm in @('AutoChkTimeout', 'CriticalSectionTimeout')) {
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\' + $nm
    if (Test-Path $k) {
        try { Emit ("  {0,-28} = {1}" -f $nm, (Get-Item $k).GetValue('')) } catch {}
    } else { Emit ("  {0,-28} : 未设置" -f $nm) }
}

# ---------------------------------------------------------------------
Head '5. 两台问题设备的 Enum 注册表'
foreach ($pat in @('VEN_10EC&DEV_5209', 'VEN_8086&DEV_1C3A')) {
    Sub $pat
    try {
        $found = @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI' -ErrorAction SilentlyContinue |
                   Where-Object { $_.PSChildName -like ('*' + $pat + '*') })
        if ($found.Count -eq 0) { Emit '  （Enum\PCI 下没有）' }
        foreach ($dev in $found) {
            Emit ('  [设备键] ' + $dev.PSChildName)
            foreach ($n in @('ClassGUID', 'Class', 'Service', 'Driver', 'ConfigFlags',
                             'DeviceDesc', 'Mfg', 'Capabilities', 'ContainerID', 'LocationInformation')) {
                $v = $dev.GetValue($n)
                if ($null -ne $v) {
                    $extra = ''
                    if ($n -eq 'ConfigFlags') {
                        $iv = [int]$v; $fl = @()
                        if ($iv -band 0x1) { $fl += 'DISABLED' }
                        if ($iv -band 0x8) { $fl += 'REINSTALL' }
                        if ($iv -band 0x20) { $fl += 'FAILEDINSTALL' }
                        if ($iv -band 0x80) { $fl += 'REBOOT' }
                        $extra = '  (' + ($fl -join '|') + ')'
                    }
                    Emit ("      {0,-22} = {1}{2}" -f $n, $v, $extra)
                }
            }
            foreach ($inst in @(Get-ChildItem $dev.PSPath -ErrorAction SilentlyContinue)) {
                Emit ('      [实例] ' + $inst.PSChildName)
                foreach ($n in @('ConfigFlags', 'Service', 'Driver', 'DeviceDesc')) {
                    $v = $inst.GetValue($n)
                    if ($null -ne $v) { Emit ("          {0,-18} = {1}" -f $n, $v) }
                }
                foreach ($sub in @(Get-ChildItem $inst.PSPath -ErrorAction SilentlyContinue)) {
                    Emit ('          <子键> ' + $sub.PSChildName)
                    if ($sub.PSChildName -eq 'DeviceInstallParams') {
                        foreach ($n in $sub.GetValueNames()) {
                            Emit ("              {0,-24} = {1}" -f $n, $sub.GetValue($n))
                        }
                    }
                }
            }
        }
    } catch { Emit ('  失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '6. 相关 Class 的过滤器（缺 UpperFilter/LowerFilter 也会卡）'
try {
    $cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class'
    foreach ($g in @(Get-ChildItem $cls -ErrorAction SilentlyContinue)) {
        $nm = $g.GetValue('Class')
        if ($nm -match 'SDHost|SmartCardReader|System|SCSIAdapter|MediumChanger|HDC|USB') {
            $uf = $g.GetValue('UpperFilters'); $lf = $g.GetValue('LowerFilters')
            Emit ("  {0,-40} {1}" -f $g.PSChildName, $nm)
            Emit ("      UpperFilters = {0}" -f (($uf -join ', ')))
            Emit ("      LowerFilters = {0}" -f (($lf -join ', ')))
            foreach ($f in (@($uf) + @($lf))) {
                if (-not $f) { continue }
                $ok = (Test-Path ('HKLM:\SYSTEM\CurrentControlSet\Services\' + $f))
                Emit ("      -> {0,-24} 服务存在: {1}" -f $f, $ok)
            }
        }
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '7. 事件 100 全字段（最近 4 次启动）—— 复核 78.5 秒落在哪个阶段'
try {
    $ev = @(Get-WinEvent -FilterHashtable @{
                LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100
            } -MaxEvents 4 -ErrorAction Stop)
    foreach ($e in $ev) {
        Emit ''
        Emit ('  === 启动 @ ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + ' ===')
        $h = [ordered]@{}
        try {
            $xml = [xml]$e.ToXml()
            foreach ($d in $xml.Event.EventData.Data) {
                $h[[string]$d.Name] = [string]$d.'#text'
            }
        } catch { Emit ('  ToXml 失败: ' + $_.Exception.Message) }
        if ($h.Count -eq 0) {
            $i = 0
            foreach ($p in $e.Properties) { $h[('Property' + $i)] = $p.Value; $i++ }
        }
        foreach ($k in @('BootTime', 'MainPathBootTime', 'BootSmssInitTime',
                         'Session0InitDuration', 'Session1InitDuration',
                         'WinLogonStartTimeMS', 'BootExplorerInitTime',
                         'BootPostBootTime', 'OtherLogonInitActivityDuration',
                         'BootIsDegradation', 'BootIsRootCauseIdentified',
                         'BootUserProfileProcessingTime', 'BootPnPInitStartTimeMS',
                         'BootPnPInitDuration', 'BootKernelInitTime')) {
            if ($h.Contains($k)) { Emit ("      {0,-34} = {1}" -f $k, $h[$k]) }
        }
        Emit '      ---- 全部字段 ----'
        foreach ($k in $h.Keys) { Emit ("      {0,-34} = {1}" -f $k, $h[$k]) }
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '8. 光驱 / 读卡器 / SD 主机控制器'
try {
    foreach ($c in @('Win32_CDROMDrive', 'Win32_DiskDrive')) {
        $r = @(Get-CimInstance $c -ErrorAction SilentlyContinue)
        Emit ("  {0} : {1} 个" -f $c, $r.Count)
        foreach ($d in $r) { Emit ("      {0} | {1} | {2}" -f $d.Caption, $d.Status, $d.DeviceID) }
    }
    $sd = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
            Where-Object { $_.PNPClass -match 'SDHost|SmartCardReader' -or $_.Name -match 'SD|Card Reader|读卡' })
    Emit ("  读卡器/SD 相关设备: {0} 个" -f $sd.Count)
    foreach ($d in $sd) {
        Emit ("      {0,-46} Status={1} Err={2}" -f $d.Name, $d.Status, $d.ConfigManagerErrorCode)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '9. 全部非零 ConfigManagerErrorCode 的设备'
try {
    $r = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
           Where-Object { $_.ConfigManagerErrorCode -ne 0 })
    Emit ("  共 {0} 个" -f $r.Count)
    foreach ($d in $r) {
        Emit ("  Err={0,-4} {1,-46} {2}" -f $d.ConfigManagerErrorCode, $d.Name, $d.DeviceID)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '10. 最近 30 天 PnP / 驱动 / 设备安装 事件'
try {
    $from = (Get-Date).AddDays(-30)
    $provs = @('Microsoft-Windows-Kernel-PnP', 'Microsoft-Windows-UserPnp',
               'Microsoft-Windows-DeviceSetupManager', 'Microsoft-Windows-Kernel-PnPConfig',
               'Microsoft-Windows-DriverFrameworks-UserMode')
    $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = $provs; StartTime = $from } -ErrorAction Stop)
    Emit ("  共 {0} 条" -f $ev.Count)
    foreach ($e in ($ev | Sort-Object TimeCreated -Descending | Select-Object -First 40)) {
        $msg = ($e.Message -replace '\s+', ' ')
        if ($msg.Length -gt 150) { $msg = $msg.Substring(0, 150) + '...' }
        Emit ("  {0}  [{1}] id={2} {3}" -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $e.ProviderName, $e.Id, $msg)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '11. Kernel-PnP 相关日志通道当前是否启用（决定下次重启能不能抓到驱动初始化）'
foreach ($lg in @('Microsoft-Windows-Kernel-PnP/Configuration',
                  'Microsoft-Windows-Kernel-PnP/Driver Watchdog',
                  'Microsoft-Windows-Kernel-Boot/Diagnostic',
                  'Microsoft-Windows-Kernel-ShimEngine/Diagnostic',
                  'Microsoft-Windows-Kernel-PnP/Device Configuration',
                  'Microsoft-Windows-DeviceSetupManager/Admin',
                  'Microsoft-Windows-DeviceSetupManager/Operational')) {
    try {
        $c = Get-WinEvent -ListLog $lg -ErrorAction Stop
        Emit ("  {0,-58} Enabled={1,-6} 记录数={2}" -f $lg, $c.IsEnabled, $c.RecordCount)
    } catch { Emit ("  {0,-58} (读不到)" -f $lg) }
}

# ---------------------------------------------------------------------
try {
    $dir = Split-Path $Report -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $lines -join "`r`n" | Set-Content -Path $Report -Encoding UTF8
    Emit ''
    Emit ('# 完整输出已写入: ' + $Report)
} catch { Write-Output ('写报告失败: ' + $_.Exception.Message) }
