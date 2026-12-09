# _gpu_fix_apply.ps1 —— 拆掉核显上的 AMD PowerXpress 代理链，让 Intel 核显回到原生 igfx 驱动
# 做法等同设备管理器「卸载设备（不删驱动）」+「扫描检测硬件改动」。
# 不重启。备份见 _backup\gpu_20260913_215955\，回滚跑那里的 RESTORE.ps1。

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$OUTDIR = 'C:\更新改造\win10-tune\_reports'
if (-not (Test-Path $OUTDIR)) { New-Item -ItemType Directory -Path $OUTDIR -Force | Out-Null }
$OUT = Join-Path $OUTDIR 'gpu_fix_apply.txt'

$lines = New-Object System.Collections.ArrayList
function Emit([string]$s = '') { [void]$lines.Add([string]$s); Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$kI  = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST
$ck1 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'

function Snap([string]$tag) {
    Emit ''
    Emit ('--- ' + $tag + ' ---')
    if (Test-Path $kI) {
        $p = Get-ItemProperty $kI -ErrorAction SilentlyContinue
        Emit ('  Enum Service      = ' + $p.Service)
        Emit ('  Enum Driver       = ' + $p.Driver)
        Emit ('  Enum ConfigFlags  = ' + $p.ConfigFlags)
    } else {
        Emit '  Enum 键不存在（设备节点当前已移除）'
    }
    $c = Get-ItemProperty $ck1 -ErrorAction SilentlyContinue
    if ($c) {
        Emit ('  类键\0001 InfPath            = ' + $c.InfPath)
        Emit ('  类键\0001 UserModeDriverName = ' + $c.UserModeDriverName)
        Emit ('  类键\0001   (...Save)        = ' + $c.UserModeDriverNameSave)
        Emit ('  类键\0001 OpenGLDriverName   = ' + $c.OpenGLDriverName)
    } else {
        Emit '  类键 \0001 不存在'
    }
    $d = Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue
    if ($d) {
        Emit ('  设备 Status=' + $d.Status + '  Problem=' + $d.Problem + '  Present=' + $d.Present)
    } else {
        Emit '  设备当前不在系统中'
    }
    Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | ForEach-Object {
        Emit ('  Win32_VideoController: ' + $_.Name + '  ->  ' + $_.InstalledDisplayDrivers)
    }
    Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'OK' } | ForEach-Object {
        Emit ('  监视器(OK): ' + $_.InstanceId)
    }
}

Head '0. 改前状态'
Snap '改前'

Head '1. 卸载 Intel 核显设备（保留驱动，等同设备管理器卸载）'
Emit ('  目标: ' + $INTEL_INST)
$r1 = & pnputil.exe /remove-device "$INTEL_INST" /subtree 2>&1
$rc1 = $LASTEXITCODE
$r1 | ForEach-Object { Emit ('    ' + $_) }
Emit ('  退出码 = ' + $rc1)

if ($rc1 -ne 0) {
    Emit ''
    Emit '  !! 带 /subtree 失败，改试不带参数'
    $r1b = & pnputil.exe /remove-device "$INTEL_INST" 2>&1
    $rc1b = $LASTEXITCODE
    $r1b | ForEach-Object { Emit ('    ' + $_) }
    Emit ('  退出码 = ' + $rc1b)
}

Start-Sleep -Seconds 3
Sub '卸载后立即看'
Emit ('  Enum 键还在吗: ' + (Test-Path $kI))
$d0 = Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue
Emit ('  设备还在吗  : ' + [bool]$d0)

Head '2. 扫描检测硬件改动（触发重新枚举 + 重新选驱动）'
$r2 = & pnputil.exe /scan-devices 2>&1
$rc2 = $LASTEXITCODE
$r2 | ForEach-Object { Emit ('    ' + $_) }
Emit ('  退出码 = ' + $rc2)

Head '3. 等待设备重新安装（最多 180 秒）'
$final = $null
for ($i = 1; $i -le 60; $i++) {
    Start-Sleep -Seconds 3
    $d = Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue
    $svc = '(无键)'
    if (Test-Path $kI) { $svc = (Get-ItemProperty $kI -ErrorAction SilentlyContinue).Service }
    $st = 'n/a'
    if ($d) { $st = $d.Status }
    Emit ('  [' + ($i * 3) + 's] 存在=' + [bool]$d + '  Status=' + $st + '  Service=' + $svc)
    if ($d -and $d.Status -eq 'OK' -and $svc -ne '(无键)') { $final = $d; break }
}

Head '4. 改后状态'
Snap '改后'

Head '5. 结果判定'
$svcNow = $null
if (Test-Path $kI) { $svcNow = (Get-ItemProperty $kI -ErrorAction SilentlyContinue).Service }
$cNow = Get-ItemProperty $ck1 -ErrorAction SilentlyContinue
Emit ('  Enum Service 现在 = ' + $svcNow)
Emit ('  类键 UserModeDriverName 现在 = ' + $cNow.UserModeDriverName)
Emit ''
if ($svcNow -eq 'igfx') {
    Emit '  ★ 成功：核显已从 AMDKMDAP 切回 Intel 的 igfx'
    Emit '  ★ 下一步：重启一次，然后读事件 100 看 Session1InitDuration 是否从 78525 ms 掉下来'
} elseif ($svcNow -eq 'AMDKMDAP') {
    Emit '  !! 仍然是 AMDKMDAP —— 说明重扫时 AMD 又抢回去了（有别的机制在写这个键）'
    Emit '  !! 那就别硬来，改走"回滚 2026-03-04 那批驱动"这条路'
} else {
    Emit ('  !! 结果异常，Service = ' + $svcNow)
    Emit '  !! 回滚方法：跑 C:\更新改造\win10-tune\_backup\gpu_20260913_215955\RESTORE.ps1'
}

Head '完成'
$lines | Out-File -FilePath $OUT -Encoding UTF8
Emit ('输出已存: ' + $OUT)
