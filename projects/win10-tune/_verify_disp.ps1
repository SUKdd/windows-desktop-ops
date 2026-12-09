# =====================================================================
#  _verify_disp.ps1 —— 验证"Intel 核显被绑到 AMD 驱动服务"这个判断
#  已知：
#    Enum\PCI\VEN_8086&DEV_0116...\3&11583659&0&10  Service = AMDKMDAP
#    Enum\PCI\VEN_1002&DEV_6760...\4&189a9b7f&0&0008 Service = amdkmdap
#    两者 Driver 分别指向 Display 类的 \0001 和 \0000
#  本脚本读 Display 类的 \0000 \0001 两个键，以及 oem4.inf / oem5.inf 的
#  实际内容 —— 看 Intel 的 INF 到底注册的是 igfx 还是 AMDKMDAP。
#  全程只读。
# =====================================================================
[CmdletBinding()]
param([string]$Report = 'C:\更新改造\win10-tune\_reports\verify_disp.txt')

$ErrorActionPreference = 'Continue'
Remove-Item Alias:H -Force -ErrorAction SilentlyContinue

$lines = New-Object System.Collections.Generic.List[string]
function Emit([string]$s = '') { $lines.Add($s); Write-Output $s }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

Emit ('# _verify_disp.ps1   ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

# ---------------------------------------------------------------------
Head '1. Display 类驱动键（{4d36e968-...}\0000 与 \0001）'
$cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
foreach ($sub in @('0000', '0001', '0002', '0003')) {
    $k = Join-Path $cls $sub
    Sub ($cls + '\' + $sub)
    if (-not (Test-Path $k)) { Emit '  (不存在)'; continue }
    try {
        $it = Get-Item $k
        foreach ($n in $it.GetValueNames() | Sort-Object) {
            $v = $it.GetValue($n)
            if ($v -is [array]) { $v = ($v -join ', ') }
            if ("$v".Length -gt 300) { $v = "$v".Substring(0, 300) + '...' }
            Emit ("      {0,-34} = {1}" -f $n, $v)
        }
        foreach ($sk in @(Get-ChildItem $k -ErrorAction SilentlyContinue)) {
            Emit ("      <子键> {0}" -f $sk.PSChildName)
        }
    } catch { Emit ('  失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '2. Display 类的过滤器'
try {
    $it = Get-Item $cls
    foreach ($n in @('Class', 'UpperFilters', 'LowerFilters', 'NoDisplayClass', 'Icon')) {
        $v = $it.GetValue($n)
        if ($null -ne $v) { Emit ("  {0,-20} = {1}" -f $n, (($v -join ', '))) }
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '3. oem*.inf 列表（按修改时间）'
$infDir = Join-Path $env:SystemRoot 'INF'
try {
    $oem = @(Get-ChildItem $infDir -Filter 'oem*.inf' -ErrorAction SilentlyContinue |
             Sort-Object LastWriteTime -Descending)
    Emit ("  共 {0} 个" -f $oem.Count)
    foreach ($f in $oem) {
        Emit ("  {0}  {1,10:N0} B  {2}" -f $f.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'), $f.Length, $f.Name)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '4. oem4.inf / oem5.inf 关键内容（Version / Manufacturer / AddService）'
foreach ($n in @('oem4.inf', 'oem5.inf')) {
    $p = Join-Path $infDir $n
    Sub $p
    if (-not (Test-Path $p)) { Emit '  (不存在)'; continue }
    try {
        $t = @(Get-Content $p -ErrorAction SilentlyContinue)
        Emit ("  共 {0:N0} 行" -f $t.Count)
        $inVer = $false
        foreach ($l in $t) {
            if ($l -match '^\s*\[Version\]') { $inVer = $true; Emit ('  ' + $l); continue }
            if ($inVer) {
                if ($l -match '^\s*\[' ) { $inVer = $false }
                elseif ($l.Trim()) { Emit ('  ' + $l.Trim()) }
            }
        }
        Emit ''
        Emit '  --- 所有 AddService / Include / Needs 行 ---'
        $cnt = 0
        foreach ($l in $t) {
            if ($l -match 'AddService\s*=|^\s*Include\s*=|^\s*Needs\s*=') {
                Emit ('  ' + $l.Trim()); $cnt++
                if ($cnt -gt 40) { Emit '  ...(截断)'; break }
            }
        }
        Emit ''
        Emit '  --- [Manufacturer] 段 ---'
        $inMan = $false
        foreach ($l in $t) {
            if ($l -match '^\s*\[Manufacturer\]') { $inMan = $true; Emit ('  ' + $l); continue }
            if ($inMan) {
                if ($l -match '^\s*\[') { break }
                if ($l.Trim()) { Emit ('  ' + $l.Trim()) }
            }
        }
    } catch { Emit ('  失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '5. 显卡控制器实况（Win32_VideoController）'
try {
    $v = @(Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue)
    Emit ("  共 {0} 个" -f $v.Count)
    foreach ($c in $v) {
        Emit ''
        Emit ("  Name            : {0}" -f $c.Name)
        Emit ("  PNPDeviceID     : {0}" -f $c.PNPDeviceID)
        Emit ("  DriverVersion   : {0}" -f $c.DriverVersion)
        Emit ("  DriverDate      : {0}" -f $c.DriverDate)
        Emit ("  Status          : {0}" -f $c.Status)
        Emit ("  InstalledDisplayDrivers : {0}" -f $c.InstalledDisplayDrivers)
        Emit ("  VideoProcessor  : {0}" -f $c.VideoProcessor)
        Emit ("  AdapterRAM      : {0}" -f $c.AdapterRAM)
        Emit ("  CurrentHorizontalResolution : {0} x {1}" -f $c.CurrentHorizontalResolution, $c.CurrentVerticalResolution)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '6. 三个显示服务的完整注册表'
foreach ($s in @('igfx', 'amdkmdap', 'amdkmdag', 'monitor')) {
    $k = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $s
    Sub $s
    if (-not (Test-Path $k)) { Emit '  (不存在)'; continue }
    try {
        $it = Get-Item $k
        foreach ($n in @('Start', 'Type', 'ErrorControl', 'Group', 'Tag', 'ImagePath',
                         'DisplayName', 'Description', 'DependOnService')) {
            $v = $it.GetValue($n)
            if ($null -ne $v) { Emit ("      {0,-18} = {1}" -f $n, (($v -join ', '))) }
        }
        Emit ("      <子键> " + (($it.GetSubKeyNames()) -join ', '))
    } catch { Emit ('  失败: ' + $_.Exception.Message) }
}

# ---------------------------------------------------------------------
Head '7. DriverStore 里的显示驱动包目录'
try {
    $fr = "$env:SystemRoot\System32\DriverStore\FileRepository"
    $hit = @(Get-ChildItem $fr -Directory -ErrorAction SilentlyContinue |
             Where-Object { $_.Name -match 'igdlh|igdkmd|igfx|atikm|atikmdag|catalyst|display|basicdisplay|basicrender|monitor' })
    Emit ("  命中 {0} 个" -f $hit.Count)
    foreach ($d in ($hit | Sort-Object LastWriteTime -Descending)) {
        Emit ("  {0}  {1}" -f $d.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'), $d.Name)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '8. 显示设备的 Driver 值指向的类键，和"当前是否在跑"'
try {
    $dd = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue |
            Where-Object { $_.PNPClass -eq 'Display' })
    foreach ($d in $dd) {
        Emit ("  {0,-30} Status={1} Err={2}" -f $d.Name, $d.Status, $d.ConfigManagerErrorCode)
        Emit ("      {0}" -f $d.DeviceID)
        Emit ("      Service={0}" -f $d.Service)
    }
} catch { Emit ('  失败: ' + $_.Exception.Message) }

# ---------------------------------------------------------------------
Head '9. 当前正在运行的显示相关内核模块'
try {
    $mods = @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue |
              Where-Object { $_.Name -match 'igfx|igdkmd|amdkmd|atikm|monitor|dxgkrnl|BasicDisplay|BasicRender' })
    foreach ($m in $mods) {
        Emit ("  {0,-16} State={1,-10} Started={2} Path={3}" -f $m.Name, $m.State, $m.Started, $m.PathName)
    }
    Emit ''
    Emit '  --- 已加载的内核模块文件 ---'
    foreach ($m in @(Get-Process -Id 4 -Module -ErrorAction SilentlyContinue |
                     Where-Object { $_.ModuleName -match 'igfx|igdkmd|amdkmd|atikm|monitor|dxgkrnl|BasicDisplay|BasicRender' })) {
        Emit ("  {0,-24} {1,12:N0} B  {2}" -f $m.ModuleName, $m.ModuleMemorySize, $m.FileName)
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
