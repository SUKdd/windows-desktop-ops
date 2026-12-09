# =====================================================================
#  _pnp80.ps1 —— 追查那 80 秒
#  思路：Windows 在两条独立路径上都量出 ~80 秒（Session1InitDuration /
#        DriverInitDuration）。已知有两台 PCI 设备处于 CM_PROB_FAILED_INSTALL
#        (0x1c)：Realtek 读卡器 10EC:5209、Intel MEI 8086:1C3A。
#        "安装失败"在启动时是要等超时的 —— 本脚本去日志里把那个超时量出来。
#  全程只读，不改任何东西。
# =====================================================================
[CmdletBinding()]
param([string]$Report = 'C:\更新改造\win10-tune\_reports\pnp80.txt')

$ErrorActionPreference = 'Continue'
$lines = New-Object System.Collections.Generic.List[string]
function W([string]$s = '') { $lines.Add($s); Write-Output $s }
function H([string]$t) {
    W ''
    W ('=' * 78)
    W ('  ' + $t)
    W ('=' * 78)
}
function T([string]$t) { W ''; W ('--- ' + $t + ' ---') }

W ('# _pnp80.ps1   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
W ('# 计算机: ' + $env:COMPUTERNAME)

# ---------------------------------------------------------------------
H '1. 当前非 OK 的设备（PnP 视角）'
try {
    $all = @(Get-PnpDevice -ErrorAction Stop)
    $bad = @($all | Where-Object { $_.Status -ne 'OK' })
    W ("  设备总数 {0}，非 OK {1} 个" -f $all.Count, $bad.Count)
    foreach ($d in ($bad | Sort-Object Status, Class, FriendlyName)) {
        W ''
        W ("  [{0,-12}] {1,-20} {2}" -f $d.Status, $d.Class, $d.FriendlyName)
        W ("      InstanceId : {0}" -f $d.InstanceId)
        W ("      Problem    : {0} = {1}" -f $d.Problem, $d.ProblemDescription)
        W ("      ClassGuid  : {0}" -f $d.ClassGuid)
        try {
            $props = @{}
            foreach ($kn in @('DEVPKEY_Device_InstallDate',
                              'DEVPKEY_Device_LastArrivalDate',
                              'DEVPKEY_Device_DriverInfPath',
                              'DEVPKEY_Device_DriverVersion',
                              'DEVPKEY_Device_DriverProvider',
                              'DEVPKEY_Device_Service')) {
                $v = Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $kn -ErrorAction SilentlyContinue
                if ($v -and $null -ne $v.Data) { $props[$kn] = $v.Data }
            }
            foreach ($k in $props.Keys) { W ("      {0,-32}: {1}" -f $k, $props[$k]) }
        } catch { W ('      (属性读取失败: ' + $_.Exception.Message + ')') }
    }
} catch { W ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
H '2. setupapi 日志：设备安装耗时排行（关键证据）'
$infDir = Join-Path $env:SystemRoot 'INF'
$cands = @()
foreach ($n in @('setupapi.dev.log', 'setupapi.offline.log', 'setupapi.app.log',
                 'setupapi.setup.log')) {
    $p = Join-Path $infDir $n
    if (Test-Path $p) {
        $fi = Get-Item $p
        W ("  {0,-24} {1,12:N0} B   改于 {2}" -f $n, $fi.Length, $fi.LastWriteTime)
        $cands += $p
    }
}
# 轮转出来的老日志
try {
    Get-ChildItem $infDir -Filter 'setupapi.dev.*.log' -ErrorAction SilentlyContinue |
        ForEach-Object { W ("  {0,-24} {1,12:N0} B   改于 {2}" -f $_.Name, $_.Length, $_.LastWriteTime) }
} catch {}

$devLog = Join-Path $infDir 'setupapi.dev.log'
if (Test-Path $devLog) {
    try {
        $txt = @(Get-Content $devLog -ErrorAction SilentlyContinue)
        W ("  setupapi.dev.log 共 {0:N0} 行" -f $txt.Count)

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
        W ("  解析出 {0} 个带起止时间的 Section" -f $recs.Count)

        T '耗时最长的 25 个 Section'
        foreach ($r in ($recs | Sort-Object Sec -Descending | Select-Object -First 25)) {
            $flag = if ($r.Sec -ge 10) { ' <<<<' } else { '' }
            W ("  {0,9:N3}s  {1}  {2}{3}" -f $r.Sec, $r.Start.ToString('MM-dd HH:mm:ss'), $r.Header, $flag)
        }

        T '涉及 10EC:5209 / 8086:1C3A 的 Section'
        $hit = @($recs | Where-Object { $_.Header -match '5209|1C3A|10EC|8086' })
        if ($hit.Count -eq 0) { W '  （没有）' }
        foreach ($r in ($hit | Sort-Object Sec -Descending | Select-Object -First 40)) {
            W ("  {0,9:N3}s  {1}  {2}" -f $r.Sec, $r.Start.ToString('MM-dd HH:mm:ss'), $r.Header)
        }

        T '最近 20 次"设备安装"类 Section（按时间）'
        $di = @($recs | Where-Object { $_.Header -match 'Device Install' } |
                Sort-Object Start -Descending | Select-Object -First 20)
        foreach ($r in $di) {
            W ("  {0}  {1,9:N3}s  {2}" -f $r.Start.ToString('MM-dd HH:mm:ss'), $r.Sec, $r.Header)
        }
    } catch { W ('  解析失败: ' + $_.Exception.Message) }
} else {
    W '  没有 setupapi.dev.log'
}

# ---------------------------------------------------------------------
H '3. 驱动搜索 / 设备安装策略（会不会跑去网上找驱动然后等超时）'
$regKeys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Device Metadata',
    'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeviceInstall\Settings',
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DeviceInstall\Settings',
    'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceInstallation',
    'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard',
    'HKLM:\SYSTEM\CurrentControlSet\Control\PnP'
)
foreach ($k in $regKeys) {
    W ''
    W ('  [' + $k + ']')
    if (-not (Test-Path $k)) { W '      (不存在)'; continue }
    try {
        $it = Get-Item $k
        $any = $false
        foreach ($n in $it.GetValueNames()) {
            $v = $it.GetValue($n)
            if ($v -is [array]) { $v = ($v -join ', ') }
            W ("      {0,-36} = {1}" -f $n, $v); $any = $true
        }
        foreach ($sk in $it.GetSubKeyNames()) { W ("      <子键> {0}" -f $sk) }
        if (-not $any) { W '      (无值)' }
    } catch { W ('      读取失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
H '4. 超时类设置'
$svcKeys = @('Disk', 'storahci', 'storport', 'atapi', 'cdrom', 'sdbus', 'sdstor',
             'storahci', 'pci', 'ACPI', 'usbhub', 'USBHUB3')
foreach ($s in ($svcKeys | Select-Object -Unique)) {
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $s
    if (-not (Test-Path $k)) { W ("  {0,-12} : (不存在)" -f $s); continue }
    try {
        $it = Get-Item $k
        $bits = @()
        foreach ($n in @('Start', 'Type', 'ErrorControl', 'Group', 'ImagePath',
                         'TimeOutValue', 'Tag', 'DisplayName')) {
            $v = $it.GetValue($n)
            if ($null -ne $v) { $bits += ('{0}={1}' -f $n, $v) }
        }
        W ("  {0,-12} : {1}" -f $s, ($bits -join '  '))
    } catch { W ("  {0,-12} : 读取失败 {1}" -f $s, $_.Exception.Message) }
}
foreach ($k in @('HKLM:\SYSTEM\CurrentControlSet\Control\ServicesPipeTimeout',
                 'HKLM:\SYSTEM\CurrentControlSet\Control\WaitToKillServiceTimeout',
                 'HKLM:\SYSTEM\CurrentControlSet\Control\WaitToKillAppTimeout',
                 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\AutoChkTimeout',
                 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\CriticalSectionTimeout')) {
    if (Test-Path $k) {
        try { W ("  {0} = {1}" -f $k.Split('\')[-1], (Get-Item $k).GetValue('')) } catch {}
    } else { W ("  {0} : 未设置" -f $k.Split('\')[-1]) }
}

# ---------------------------------------------------------------------
H '5. 两台问题设备的 Enum 注册表'
foreach ($pat in @('VEN_10EC&DEV_5209', 'VEN_8086&DEV_1C3A')) {
    T $pat
    try {
        $found = @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI' -ErrorAction SilentlyContinue |
                   Where-Object { $_.PSChildName -like ('*' + $pat + '*') })
        if ($found.Count -eq 0) { W '  （Enum\PCI 下没有）' }
        foreach ($dev in $found) {
            W ('  [设备键] ' + $dev.PSChildName)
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
                    W ("      {0,-22} = {1}{2}" -f $n, $v, $extra)
                }
            }
            foreach ($inst in @(Get-ChildItem $dev.PSPath -ErrorAction SilentlyContinue)) {
                W ('      [实例] ' + $inst.PSChildName)
                foreach ($n in @('ConfigFlags', 'Service', 'Driver', 'DeviceDesc')) {
                    $v = $inst.GetValue($n)
                    if ($null -ne $v) { W ("          {0,-18} = {1}" -f $n, $v) }
                }
                foreach ($sub in @(Get-ChildItem $inst.PSPath -ErrorAction SilentlyContinue)) {
                    W ('          <子键> ' + $sub.PSChildName)
                    if ($sub.PSChildName -eq 'DeviceInstallParams') {
                        foreach ($n in $sub.GetValueNames()) {
                            W ("              {0,-24} = {1}" -f $n, $sub.GetValue($n))
                        }
                    }
                }
            }
        }
    } catch { W ('  失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
H '6. 这两台设备的 Class 过滤器（缺 UpperFilter/LowerFilter 也会卡）'
try {
    $cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class'
    foreach ($g in @(Get-ChildItem $cls -ErrorAction SilentlyContinue)) {
        $nm = $g.GetValue('Class')
        if ($nm -match 'SDHost|SmartCardReader|System|SCSIAdapter|MediumChanger|HDC') {
            $uf = $g.GetValue('UpperFilters'); $lf = $g.GetValue('LowerFilters')
            W ("  {0,-34} {1}" -f $g.PSChildName, $nm)
            W ("      UpperFilters = {0}" -f (($uf -join ', ')))
            W ("      LowerFilters = {0}" -f (($lf -join ', ')))
            foreach ($f in (@($uf) + @($lf))) {
                if (-not $f) { continue }
                $ok = (Test-Path ('HKLM:\SYSTEM\CurrentControlSet\Services\' + $f))
                W ("      -> {0,-24} 服务存在: {1}" -f $f, $ok)
            }
        }
    }
} catch { W ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
H '7. 事件 100 全字段（最近 4 次启动）—— 复核 78.5 秒落在哪个阶段'
try {
    $ev = @(Get-WinEvent -FilterHashtable @{
                LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100
            } -MaxEvents 4 -ErrorAction Stop)
    foreach ($e in $ev) {
        W ''
        W ('  === 启动 @ ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + ' ===')
        $h = @{}
        foreach ($p in $e.Properties) {
            try { $h[$p.Name] = $p.Value } catch {}
        }
        foreach ($k in @('BootTime', 'MainPathBootTime', 'BootSmssInitTime',
                         'Session0InitDuration', 'Session1InitDuration',
                         'WinLogonStartTimeMS', 'BootExplorerInitTime',
                         'BootPostBootTime', 'OtherLogonInitActivityDuration',
                         'BootIsDegradation', 'BootIsRootCauseIdentified',
                         'BootUserProfileProcessingTime', 'BootPnPInitStartTimeMS',
                         'BootPnPInitDuration', 'BootKernelInitTime')) {
            if ($h.ContainsKey($k)) { W ("      {0,-34} = {1}" -f $k, $h[$k]) }
        }
        W ('      ---- 全部字段 ----')
        foreach ($k in ($h.Keys | Sort-Object)) { W ("      {0,-34} = {1}" -f $k, $h[$k]) }
    }
} catch { W ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
H '8. 光驱 / 读卡器 / SD 主机控制器 是否存在'
try {
    foreach ($c in @('Win32_CDROMDrive', 'Win32_DiskDrive')) {
        $r = @(Get-CimInstance $c -ErrorAction SilentlyContinue)
        W ("  {0} : {1} 个" -f $c, $r.Count)
        foreach ($d in $r) {
            W ("      {0} | {1} | {2}" -f $d.Caption, $d.Status, $d.DeviceID)
        }
    }
    $sd = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
            Where-Object { $_.PNPClass -match 'SDHost|SmartCardReader' -or $_.Name -match 'SD|Card Reader|读卡' })
    W ("  读卡器/SD 相关设备: {0} 个" -f $sd.Count)
    foreach ($d in $sd) {
        W ("      {0,-46} Status={1} Err={2}" -f $d.Name, $d.Status, $d.ConfigManagerErrorCode)
    }
} catch { W ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
H '9. 全部非零 ConfigManagerErrorCode 的设备（含原因码）'
try {
    $r = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
           Where-Object { $_.ConfigManagerErrorCode -ne 0 })
    W ("  共 {0} 个" -f $r.Count)
    foreach ($d in $r) {
        W ("  Err={0,-4} {1,-46} {2}" -f $d.ConfigManagerErrorCode, $d.Name, $d.DeviceID)
    }
} catch { W ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
H '10. 最近 30 天内 系统日志里的 PnP / 驱动 / 设备安装 事件'
try {
    $from = (Get-Date).AddDays(-30)
    $f = @{ LogName = 'System'; StartTime = $from }
    $ev = @(Get-WinEvent -FilterHashtable $f -ErrorAction Stop |
            Where-Object { $_.ProviderName -match 'PnP|Driver|Kernel-PnP|UserPnp|DeviceSetup' })
    W ("  共 {0} 条" -f $ev.Count)
    foreach ($e in ($ev | Sort-Object TimeCreated -Descending | Select-Object -First 40)) {
        $msg = ($e.Message -replace '\s+', ' ')
        if ($msg.Length -gt 150) { $msg = $msg.Substring(0, 150) + '...' }
        W ("  {0}  [{1}] {2}" -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $e.ProviderName, $msg)
    }
} catch { W ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
try {
    $dir = Split-Path $Report -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $lines -join "`r`n" | Set-Content -Path $Report -Encoding UTF8
    W ''
    W ('# 完整输出已写入: ' + $Report)
} catch { Write-Output ('写报告失败: ' + $_.Exception.Message) }
