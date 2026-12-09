# _gpu_check.ps1 —— 修复后的状态复核（只读，避开会挂住的 Win32_VideoController）
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$kI = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST

function Emit([string]$s = '') { Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }

Head '1. Intel 核显设备状态'
$d = Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue
if ($d) {
    Emit ('  Status             = ' + $d.Status)
    Emit ('  Problem            = ' + $d.Problem)
    Emit ('  ProblemDescription = ' + $d.ProblemDescription)
    Emit ('  Present            = ' + $d.Present)
    Emit ('  Class              = ' + $d.Class)
    Emit ('  FriendlyName       = ' + $d.FriendlyName)
} else { Emit '  设备不在系统中' }

Head '2. Enum 键 / 类键'
if (Test-Path $kI) {
    $p = Get-ItemProperty $kI -ErrorAction SilentlyContinue
    Emit ('  Service     = ' + $p.Service)
    Emit ('  ConfigFlags = ' + $p.ConfigFlags)
    Emit ('  DeviceDesc  = ' + $p.DeviceDesc)
}
$ck1 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
$c = Get-ItemProperty $ck1 -ErrorAction SilentlyContinue
Emit ('  InfPath             = ' + $c.InfPath)
Emit ('  InfSection          = ' + $c.InfSection)
Emit ('  UserModeDriverName  = ' + $c.UserModeDriverName)
Emit ('  OpenGLDriverName    = ' + $c.OpenGLDriverName)
Emit ('  CoInstallers32      = ' + $c.CoInstallers32)

Head '3. 服务状态'
foreach ($n in 'igfx', 'amdkmdap', 'amdkmdag', 'monitor', 'BasicDisplay', 'BasicRender') {
    $s = Get-Service -Name $n -ErrorAction SilentlyContinue
    if ($s) { Emit ('  ' + $n.PadRight(14) + $s.Status) } else { Emit ('  ' + $n.PadRight(14) + '不存在') }
}

Head '4. 监视器设备'
Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | ForEach-Object {
    Emit ('  [' + $_.Status + '] ' + $_.InstanceId)
}

Head '5. 最近 40 分钟的 Driver Watchdog（看有没有新的长耗时）'
$since = (Get-Date).AddMinutes(-40)
try {
    $evs = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Driver Watchdog'; StartTime = $since } -ErrorAction SilentlyContinue
    if ($evs) {
        foreach ($e in $evs) {
            $m = $e.Message -replace "`r`n", ' | '
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] id=' + $e.Id + '  ' + $m)
        }
    } else { Emit '  (无新事件)' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '6. 最近 40 分钟 System 日志里的错误/警告（前 25 条）'
try {
    $se = Get-WinEvent -FilterHashtable @{ LogName = 'System'; Level = 1, 2, 3; StartTime = $since } -MaxEvents 25 -ErrorAction SilentlyContinue
    if ($se) {
        foreach ($e in $se) {
            $m = ($e.Message -replace "`r`n", ' ')
            if ($m.Length -gt 150) { $m = $m.Substring(0, 150) + '…' }
            Emit ('  [' + $e.TimeCreated.ToString('HH:mm:ss') + '] ' + $e.ProviderName + ' id=' + $e.Id + ' | ' + $m)
        }
    } else { Emit '  (无)' }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '7. 是否有待重启标志'
$pfr = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name PendingFileRenameOperations -ErrorAction SilentlyContinue).PendingFileRenameOperations
Emit ('  PendingFileRenameOperations: ' + $(if ($pfr) { $pfr.Count.ToString() + ' 条' } else { '无' }))
Emit ('  RebootPending(CBS): ' + (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending'))
Emit ('  RebootRequired(WU): ' + (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'))

Head '8. 当前显示模式（不用 WMI）'
Add-Type -AssemblyName System.Windows.Forms -ErrorAction SilentlyContinue
try {
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    Emit ('  主屏分辨率: ' + $b.Width + ' x ' + $b.Height)
    Emit ('  显示器数量: ' + [System.Windows.Forms.Screen]::AllScreens.Count)
} catch { Emit ('  读不到: ' + $_.Exception.Message) }

Head '完成'
