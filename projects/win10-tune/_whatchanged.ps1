# =====================================================================
#  _whatchanged.ps1 —— 2026-03-04 前后到底改了什么？
#  已知：Session1InitDuration 在 2026-03-04(260ms) → 2026-03-08(78494ms)
#        之间从 0.26 秒跳到 78.5 秒，之后 24 次启动全部 ~78.5 秒。
#        同一天 Driver Watchdog 记录 monitor 设备添加耗时 78612 毫秒。
#  本脚本找"那天装了什么/改了什么"。全程只读。
# =====================================================================
[CmdletBinding()]
param([string]$Report = 'C:\更新改造\win10-tune\_reports\whatchanged.txt')

$ErrorActionPreference = 'Continue'
Remove-Item Alias:H -Force -ErrorAction SilentlyContinue

$lines = New-Object System.Collections.Generic.List[string]
function Emit([string]$s = '') { $lines.Add($s); Write-Output $s }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$A = [datetime]'2026-02-25'
$B = [datetime]'2026-03-15'

Emit ('# _whatchanged.ps1   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Emit ('# 目标区间: ' + $A.ToString('yyyy-MM-dd') + ' ~ ' + $B.ToString('yyyy-MM-dd'))

# ---------------------------------------------------------------------
Head '1. 关键目录里在 2026-02-25 ~ 03-15 之间被改动的文件'
$dirs = @(
    "$env:SystemRoot\System32\drivers",
    "$env:SystemRoot\INF",
    "$env:SystemRoot\Fonts",
    "$env:SystemRoot\System32\config",
    "$env:SystemRoot\System32\spool\drivers\x64\3",
    "$env:SystemRoot\System32\DriverStore\FileRepository"
)
foreach ($d in $dirs) {
    Sub $d
    if (-not (Test-Path $d)) { Emit '  (不存在)'; continue }
    try {
        $hit = @(Get-ChildItem $d -ErrorAction SilentlyContinue |
                 Where-Object { $_.LastWriteTime -ge $A -and $_.LastWriteTime -le $B })
        Emit ("  命中 {0} 个" -f $hit.Count)
        foreach ($f in ($hit | Sort-Object LastWriteTime)) {
            $sz = if ($f.PSIsContainer) { '<目录>' } else { ('{0:N0} B' -f $f.Length) }
            Emit ("      {0}  {1,14}  {2}" -f $f.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'), $sz, $f.Name)
        }
    } catch { Emit ('  失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '2. 字体缓存文件（老机器 vs 本机对照：本机 19.44MB / 2025-10-14）'
foreach ($p in @("$env:SystemRoot\Fonts\StaticCache.dat",
                 "$env:SystemRoot\System32\FNTCACHE.DAT",
                 "$env:SystemRoot\ServiceProfiles\LocalService\AppData\Local\FontCache\StaticCache.dat",
                 "$env:SystemRoot\ServiceProfiles\LocalService\AppData\Local\FontCache\FontCache-S-1-5-18.dat")) {
    if (Test-Path $p) {
        $fi = Get-Item $p
        Emit ("  {0,-90} {1,10:N2} MB  改于 {2}" -f $p, ($fi.Length / 1MB), $fi.LastWriteTime)
    } else {
        Emit ("  {0,-90} (不存在)" -f $p)
    }
}
try {
    $fc = "$env:SystemRoot\ServiceProfiles\LocalService\AppData\Local\FontCache"
    if (Test-Path $fc) {
        Emit ''
        Emit '  FontCache 目录内容:'
        foreach ($f in @(Get-ChildItem $fc -Recurse -File -ErrorAction SilentlyContinue)) {
            Emit ("      {0}  {1,12:N0} B  {2}" -f $f.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'), $f.Length, $f.Name)
        }
    }
} catch {}

# ---------------------------------------------------------------------
Head '3. 已安装的更新（最近 40 条，按安装日期）'
try {
    $hf = @(Get-HotFix -ErrorAction SilentlyContinue | Sort-Object InstalledOn -Descending | Select-Object -First 40)
    foreach ($h in $hf) {
        Emit ("  {0}  {1,-16} {2}" -f $h.InstalledOn, $h.HotFixID, $h.Description)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '4. 已安装程序里 InstallDate 落在 2026-02/03 的'
$roots = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
try {
    $all = @(Get-ItemProperty $roots -ErrorAction SilentlyContinue)
    $hit = @($all | Where-Object { $_.InstallDate -match '^202602|^202603' })
    Emit ("  命中 {0} 个（共 {1} 个已安装项）" -f $hit.Count, $all.Count)
    foreach ($p in ($hit | Sort-Object InstallDate)) {
        Emit ("  {0}  {1}" -f $p.InstallDate, $p.DisplayName)
        Emit ("        {0}" -f $p.InstallLocation)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '5. setupapi 轮转日志里 2026-02-25 ~ 03-15 的设备安装'
$rot = "$env:SystemRoot\INF\setupapi.dev.20260429_102531.log"
if (Test-Path $rot) {
    $fi = Get-Item $rot
    Emit ("  {0}  {1:N0} B  改于 {2}" -f $fi.Name, $fi.Length, $fi.LastWriteTime)
    try {
        $txt = @(Get-Content $rot -ErrorAction SilentlyContinue)
        Emit ("  共 {0:N0} 行" -f $txt.Count)
        $recs = New-Object System.Collections.Generic.List[object]
        $cur = $null; $start = $null
        foreach ($l in $txt) {
            if ($l -match '^>>>\s+\[(?<h>.+?)\]\s*$') { $cur = $Matches['h']; $start = $null; continue }
            if ($cur -and $l -match 'Section start\s+(?<t>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})') {
                try { $start = [datetime]::ParseExact($Matches['t'], 'yyyy/MM/dd HH:mm:ss.fff',
                        [System.Globalization.CultureInfo]::InvariantCulture) } catch { $start = $null }
                continue
            }
            if ($cur -and $l -match 'Section end\s+(?<t>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}\.\d{3})') {
                $end = $null
                try { $end = [datetime]::ParseExact($Matches['t'], 'yyyy/MM/dd HH:mm:ss.fff',
                        [System.Globalization.CultureInfo]::InvariantCulture) } catch {}
                if ($start -and $end) {
                    $recs.Add([pscustomobject]@{ Header=$cur; Start=$start
                        Sec=[math]::Round(($end-$start).TotalSeconds,3) })
                }
                $cur = $null; $start = $null; continue
            }
        }
        Emit ("  解析出 {0} 个 Section" -f $recs.Count)
        if ($recs.Count -gt 0) {
            Emit ("  日期范围: {0} ~ {1}" -f ($recs | Sort-Object Start | Select-Object -First 1).Start,
                                              ($recs | Sort-Object Start | Select-Object -Last 1).Start)
        }
        Sub '区间内的 Section'
        $win = @($recs | Where-Object { $_.Start -ge $A -and $_.Start -le $B } | Sort-Object Start)
        Emit ("  共 {0} 个" -f $win.Count)
        foreach ($r in $win) {
            Emit ("  {0}  {1,9:N3}s  {2}" -f $r.Start.ToString('yyyy-MM-dd HH:mm:ss'), $r.Sec, $r.Header)
        }
        Sub '耗时最长的 20 个（全日志）'
        foreach ($r in ($recs | Sort-Object Sec -Descending | Select-Object -First 20)) {
            Emit ("  {0}  {1,12:N3}s  {2}" -f $r.Start.ToString('yyyy-MM-dd HH:mm:ss'), $r.Sec, $r.Header)
        }
    } catch { Emit ('  解析失败: ' + $_.Exception.Message) }
} else { Emit '  没有轮转日志' }

# ---------------------------------------------------------------------
Head '6. 当前显示/监视器设备的驱动绑定'
try {
    $dev = @(Get-PnpDevice -Class Display, Monitor -ErrorAction SilentlyContinue)
    Emit ("  共 {0} 个" -f $dev.Count)
    foreach ($d in $dev) {
        Emit ''
        Emit ("  [{0}] {1}" -f $d.Status, $d.FriendlyName)
        Emit ("      InstanceId : {0}" -f $d.InstanceId)
        Emit ("      Problem    : {0}" -f $d.Problem)
        foreach ($kn in @('DEVPKEY_Device_DriverInfPath', 'DEVPKEY_Device_DriverVersion',
                          'DEVPKEY_Device_DriverProvider', 'DEVPKEY_Device_DriverDate',
                          'DEVPKEY_Device_Service', 'DEVPKEY_Device_InstallDate')) {
            try {
                $v = Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName $kn -ErrorAction SilentlyContinue
                if ($v -and $null -ne $v.Data) { Emit ("      {0,-32}: {1}" -f $kn, $v.Data) }
            } catch {}
        }
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '7. Enum\DISPLAY 与 Enum\PCI 下的显卡/监视器键'
foreach ($base in @('HKLM:\SYSTEM\CurrentControlSet\Enum\DISPLAY',
                    'HKLM:\SYSTEM\CurrentControlSet\Enum\Monitor')) {
    Sub $base
    if (-not (Test-Path $base)) { Emit '  (不存在)'; continue }
    foreach ($k in @(Get-ChildItem $base -ErrorAction SilentlyContinue)) {
        Emit ('  [键] ' + $k.PSChildName)
        foreach ($inst in @(Get-ChildItem $k.PSPath -ErrorAction SilentlyContinue)) {
            $cf = $inst.GetValue('ConfigFlags')
            $sv = $inst.GetValue('Service')
            $dv = $inst.GetValue('Driver')
            $dd = $inst.GetValue('DeviceDesc')
            Emit ("      实例 {0}  ConfigFlags={1} Service={2} Driver={3}" -f $inst.PSChildName, $cf, $sv, $dv)
            Emit ("           DeviceDesc = {0}" -f $dd)
        }
    }
}
Sub 'PCI 下的两个显示控制器'
foreach ($pat in @('VEN_8086&DEV_0116', 'VEN_1002&DEV_6760', 'VEN_1002')) {
    try {
        $found = @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI' -ErrorAction SilentlyContinue |
                   Where-Object { $_.PSChildName -like ('*' + $pat + '*') })
        if ($found.Count -eq 0) { continue }
        foreach ($dev in $found) {
            Emit ('  [设备键] ' + $dev.PSChildName)
            foreach ($n in @('ClassGUID', 'Service', 'Driver', 'ConfigFlags', 'DeviceDesc', 'Mfg')) {
                $v = $dev.GetValue($n)
                if ($null -ne $v) { Emit ("      {0,-14} = {1}" -f $n, $v) }
            }
            foreach ($inst in @(Get-ChildItem $dev.PSPath -ErrorAction SilentlyContinue)) {
                Emit ('      实例 ' + $inst.PSChildName)
                foreach ($n in @('ConfigFlags', 'Service', 'Driver')) {
                    $v = $inst.GetValue($n)
                    if ($null -ne $v) { Emit ("          {0,-14} = {1}" -f $n, $v) }
                }
            }
        }
    } catch {}
}

# ---------------------------------------------------------------------
Head '8. 显示驱动服务与文件'
foreach ($s in @('amdkmdap', 'atikmdag', 'amdkmdag', 'igfx', 'igfxtray', 'monitor', 'BasicDisplay', 'BasicRender')) {
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $s
    if (-not (Test-Path $k)) { Emit ("  {0,-14} : (不存在)" -f $s); continue }
    try {
        $it = Get-Item $k
        $ip = $it.GetValue('ImagePath')
        Emit ("  {0,-14} : Start={1} Type={2} Group={3} ImagePath={4}" -f `
              $s, $it.GetValue('Start'), $it.GetValue('Type'), $it.GetValue('Group'), $ip)
        if ($ip) {
            $p = $ip -replace '^\\SystemRoot', $env:SystemRoot
            $p = $p -replace '^\\\?\?\\', ''
            if ($p -notmatch '^[A-Za-z]:' -and $p -notmatch '^\\') { $p = Join-Path "$env:SystemRoot\System32\drivers" $p }
            if (Test-Path $p) {
                $fi = Get-Item $p
                Emit ("                 文件 {0}  {1:N0} B  改于 {2}  版本 {3}" -f `
                      $fi.Name, $fi.Length, $fi.LastWriteTime, $fi.VersionInfo.FileVersion)
            } else { Emit ("                 文件不存在: {0}" -f $p) }
        }
    } catch { Emit ("  {0,-14} : 读取失败 {1}" -f $s, $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '9. Windows Update 客户端日志（2026-02-25 ~ 03-15）'
try {
    $ev = @(Get-WinEvent -FilterHashtable @{
        LogName = 'Microsoft-Windows-WindowsUpdateClient/Operational'
        StartTime = $A; EndTime = $B
    } -ErrorAction Stop)
    Emit ("  共 {0} 条" -f $ev.Count)
    foreach ($e in ($ev | Sort-Object TimeCreated)) {
        $msg = ($e.Message -replace '\s+', ' ')
        if ($msg.Length -gt 140) { $msg = $msg.Substring(0, 140) + '...' }
        Emit ("  {0}  id={1,-6} {2}" -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $e.Id, $msg)
    }
} catch { Emit ('  失败/无记录: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '10. 第三方驱动包（pnputil）'
try {
    $out = & pnputil.exe /enum-drivers 2>$null
    $cur = @{}
    foreach ($l in $out) {
        if ($l -match '^\s*发布名称\s*:\s*(.+)$' -or $l -match '^\s*Published Name\s*:\s*(.+)$') { $cur = @{ Pub = $Matches[1].Trim() } }
        elseif ($l -match '^\s*原始名称\s*:\s*(.+)$' -or $l -match '^\s*Original Name\s*:\s*(.+)$') { $cur['Orig'] = $Matches[1].Trim() }
        elseif ($l -match '^\s*提供程序\s*:\s*(.+)$' -or $l -match '^\s*Provider\s*:\s*(.+)$') { $cur['Prov'] = $Matches[1].Trim() }
        elseif ($l -match '^\s*类\s*:\s*(.+)$' -or $l -match '^\s*Class\s*:\s*(.+)$') { $cur['Class'] = $Matches[1].Trim() }
        elseif ($l -match '^\s*版本\s*:\s*(.+)$' -or $l -match '^\s*Version\s*:\s*(.+)$') { $cur['Ver'] = $Matches[1].Trim() }
        elseif ($l -match '^\s*驱动程序日期\s*:\s*(.+)$' -or $l -match '^\s*Driver Date\s*:\s*(.+)$') {
            $cur['Date'] = $Matches[1].Trim()
            Emit ("  {0,-16} {1,-10} {2,-26} {3,-22} {4} / {5}" -f `
                  $cur['Pub'], $cur['Class'], $cur['Prov'], $cur['Ver'], $cur['Date'], $cur['Orig'])
        }
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
try {
    $dir = Split-Path $Report -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $lines -join "`r`n" | Set-Content -Path $Report -Encoding UTF8
    Emit ''
    Emit ('# 完整输出已写入: ' + $Report)
} catch { Write-Output ('写报告失败: ' + $_.Exception.Message) }
