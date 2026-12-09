# _gpu_fix_prep.ps1 —— 动手前的准备：① 权限自检 ② 内屏挂哪个显卡 ③ 注册表全量备份 + 回滚脚本
# 不改任何配置。

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$OUTDIR = 'C:\更新改造\win10-tune\_reports'
if (-not (Test-Path $OUTDIR)) { New-Item -ItemType Directory -Path $OUTDIR -Force | Out-Null }
$OUT = Join-Path $OUTDIR 'gpu_prep.txt'

$lines = New-Object System.Collections.ArrayList
function Emit([string]$s = '') { [void]$lines.Add([string]$s); Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$AMD_INST   = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'

Head '1. ★ 权限自检（不是管理员就动不了设备）'
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$wp = New-Object Security.Principal.WindowsPrincipal($id)
Emit ('  当前用户        : ' + $id.Name)
Emit ('  IsInRole(str)   : ' + $wp.IsInRole('Administrator'))
Emit ('  IsInRole(BuiltIn): ' + $wp.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))
Emit ('  令牌类型        : ' + $id.Token)

Sub 'whoami /groups 里的管理员组'
$g = & whoami.exe /groups 2>&1
$g | Select-String -Pattern 'S-1-5-32-544' | ForEach-Object { Emit ('  ' + $_.Line.Trim()) }

Sub '提权令牌才有的特权'
$pv = & whoami.exe /priv 2>&1
foreach ($n in 'SeDebugPrivilege', 'SeTakeOwnershipPrivilege', 'SeLoadDriverPrivilege', 'SeBackupPrivilege', 'SeRestorePrivilege') {
    $s = '无'
    if ($pv | Select-String -Pattern $n) { $s = '有' }
    Emit ('  ' + $n.PadRight(26) + $s)
}

Sub '实测能否写 HKLM'
try {
    $tk = 'HKLM:\SYSTEM\CurrentControlSet\Services\__wb_perm_test__'
    New-Item -Path $tk -Force -ErrorAction Stop | Out-Null
    Remove-Item $tk -Force -ErrorAction SilentlyContinue
    Emit '  可以写 HKLM  ✓'
} catch { Emit ('  !! 不能写 HKLM : ' + $_.Exception.Message) }

Sub 'net session 测试（提权才成功）'
$ns = & net.exe session 2>&1
Emit ('  ' + (($ns | Out-String).Trim()))

Sub 'pnputil 是否支持 /remove-device'
$ph = & pnputil.exe /? 2>&1
$hit = $ph | Select-String -Pattern 'remove-device'
$s2 = '不支持'
if ($hit) { $s2 = '支持 ✓' }
Emit ('  ' + $s2)

Head '2. ★ 内屏挂在哪个显卡上（决定拆链后屏幕还亮不亮）'
foreach ($m in (Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue)) {
    Emit ('  [' + $m.Status + '] ' + $m.InstanceId)
    $par = (Get-PnpDeviceProperty -InstanceId $m.InstanceId -KeyName 'DEVPKEY_Device_Parent' -ErrorAction SilentlyContinue).Data
    if ($par) {
        $pn = (Get-PnpDevice -InstanceId $par -ErrorAction SilentlyContinue).FriendlyName
        Emit ('        父设备 : ' + $par)
        Emit ('        父名称 : ' + $pn)
    } else { Emit '        父设备 : (读不到)' }
}

Sub '两块显卡各自的子设备'
foreach ($d in (Get-PnpDevice -Class Display -ErrorAction SilentlyContinue)) {
    Emit ('  ' + $d.FriendlyName + '   [' + $d.Status + ']')
    $kids = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_Children' -ErrorAction SilentlyContinue).Data
    if ($kids) { $kids | ForEach-Object { Emit ('        子: ' + $_) } } else { Emit '        子: (无)' }
}

Sub '两块显卡的位置信息'
foreach ($d in (Get-PnpDevice -Class Display -ErrorAction SilentlyContinue)) {
    $loc = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName 'DEVPKEY_Device_LocationInfo' -ErrorAction SilentlyContinue).Data
    Emit ('  ' + $d.FriendlyName + '  ->  ' + $loc)
}

Head '3. 注册表全量备份 + 生成回滚脚本'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$bk = 'C:\更新改造\win10-tune\_backup\gpu_' + $stamp
New-Item -ItemType Directory -Path $bk -Force | Out-Null
Emit ('  备份目录: ' + $bk)

$keys = @(
    @{ n = '01_enum_intel';  k = 'HKLM\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10' },
    @{ n = '02_enum_amd';    k = 'HKLM\SYSTEM\CurrentControlSet\Enum\PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008' },
    @{ n = '03_class_display'; k = 'HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}' },
    @{ n = '04_svc_amdkmdap'; k = 'HKLM\SYSTEM\CurrentControlSet\Services\amdkmdap' },
    @{ n = '05_svc_amdkmdag'; k = 'HKLM\SYSTEM\CurrentControlSet\Services\amdkmdag' },
    @{ n = '06_svc_igfx';     k = 'HKLM\SYSTEM\CurrentControlSet\Services\igfx' },
    @{ n = '07_class_monitor'; k = 'HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e96e-e325-11ce-bfc1-08002be10318}' }
)
foreach ($it in $keys) {
    $f = Join-Path $bk ($it.n + '.reg')
    $o = & reg.exe export $it.k $f /y 2>&1
    $okmark = 'OK'
    if (-not (Test-Path $f)) { $okmark = '!! 失败' }
    Emit ('  ' + $it.n.PadRight(18) + ' ' + $okmark + '   ' + (($o | Out-String).Trim()))
}

Sub '把 Intel 类键全部值另存一份可读文本'
$ck = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
$cp = Get-ItemProperty $ck -ErrorAction SilentlyContinue
$dump = $cp.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Sort-Object Name | ForEach-Object {
    $v = $_.Value
    if ($v -is [array]) { $v = ($v -join ',') }
    $_.Name + '=' + $v
}
$dump | Out-File (Join-Path $bk '08_class_0001_values.txt') -Encoding UTF8

Sub '生成一键回滚脚本 RESTORE.ps1'
$sb = New-Object System.Text.StringBuilder
[void]$sb.AppendLine('# 一键回滚：把显卡相关的注册表恢复到备份时的状态')
[void]$sb.AppendLine('$ErrorActionPreference = "Continue"')
[void]$sb.AppendLine('$here = Split-Path -Parent $MyInvocation.MyCommand.Path')
[void]$sb.AppendLine('Write-Host ("备份目录: " + $here)')
[void]$sb.AppendLine('Get-ChildItem $here -Filter *.reg | Sort-Object Name | ForEach-Object {')
[void]$sb.AppendLine('    Write-Host ("  import " + $_.Name)')
[void]$sb.AppendLine('    & reg.exe import $_.FullName')
[void]$sb.AppendLine('}')
[void]$sb.AppendLine('Write-Host "回滚完成。设备需重新枚举或重启才生效。"')
$enc = New-Object System.Text.UTF8Encoding($true)
[System.IO.File]::WriteAllText((Join-Path $bk 'RESTORE.ps1'), $sb.ToString(), $enc)

Emit ''
Emit ('  备份目录内容:')
Get-ChildItem $bk | ForEach-Object { Emit ('    ' + $_.Name.PadRight(30) + $_.Length + ' B') }

Head '完成'
$lines | Out-File -FilePath $OUT -Encoding UTF8
Emit ('输出已存: ' + $OUT)
