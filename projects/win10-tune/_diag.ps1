<#
=====================================================================
  只读体检 —— 不改动任何设置
=====================================================================
  通过 SSH 在远端执行，结果直接打到标准输出（远端 -> 我这边）。
  只读，不写注册表、不改服务、不删文件。
=====================================================================
#>

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

function Sec { param([string]$t) Write-Output ''; Write-Output ('=' * 58); Write-Output "  $t"; Write-Output ('=' * 58) }

$elev = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

Sec '会话信息'
Write-Output ("用户      : {0}" -f [Environment]::UserName)
Write-Output ("已提权    : {0}    <- False 表示改不了 HKLM/服务" -f $elev)
Write-Output ("计算机名  : {0}" -f [Environment]::MachineName)
Write-Output ("系统      : {0}" -f (Get-CimInstance Win32_OperatingSystem).Caption)
Write-Output ("版本      : {0}" -f (Get-CimInstance Win32_OperatingSystem).Version)
Write-Output ("安装日期  : {0}" -f (Get-CimInstance Win32_OperatingSystem).InstallDate)
$up = (Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Output ("已开机    : {0} 天 {1} 小时" -f $up.Days, $up.Hours)

Sec '硬件'
try {
    $cs = Get-CimInstance Win32_ComputerSystem
    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    Write-Output ("CPU       : {0}" -f $cpu.Name)
    Write-Output ("核心/线程 : {0} / {1}    主频 {2} MHz" -f $cpu.NumberOfCores, $cpu.NumberOfLogicalProcessors, $cpu.MaxClockSpeed)
    Write-Output ("机型      : {0} {1}" -f $cs.Manufacturer, $cs.Model)
    Write-Output ("物理内存  : {0:N2} GB" -f ($cs.TotalPhysicalMemory / 1GB))
    $os = Get-CimInstance Win32_OperatingSystem
    Write-Output ("可用内存  : {0:N2} GB" -f ($os.FreePhysicalMemory / 1MB))
    Write-Output ("内存条    :")
    Get-CimInstance Win32_PhysicalMemory | ForEach-Object {
        Write-Output ("    {0,6:N0} MB  {1} MHz  {2}" -f ($_.Capacity/1MB), $_.Speed, $_.Manufacturer)
    }
    Write-Output ("内存插槽  : 共 {0} 个，已用 {1} 个" -f `
        (Get-CimInstance Win32_PhysicalMemoryArray).MemoryDevices,
        (Get-CimInstance Win32_PhysicalMemory | Measure-Object).Count)
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '磁盘（最关键的一项）'
try {
    Get-PhysicalDisk | ForEach-Object {
        Write-Output ("  {0,-28} 类型={1,-8} 容量={2,7:N1} GB  健康={3}" -f `
            $_.FriendlyName, $_.MediaType, ($_.Size/1GB), $_.HealthStatus)
    }
    Write-Output ''
    Write-Output '  分区:'
    Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object {
        Write-Output ("    {0}  总 {1,7:N1} GB  可用 {2,7:N1} GB  ({3:P1} 已用)" -f `
            $_.DeviceID, ($_.Size/1GB), ($_.FreeSpace/1GB), (1 - $_.FreeSpace/$_.Size))
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '开机耗时（最近 5 次，来自诊断性能日志）'
try {
    $ev = @(Get-WinEvent -LogName 'Microsoft-Windows-Diagnostics-Performance/Operational' -MaxEvents 200 -ErrorAction Stop |
            Where-Object { $_.Id -eq 100 } | Select-Object -First 5)
    if ($ev.Count -eq 0) { Write-Output '  （没有记录）' }
    foreach ($e in $ev) {
        $x = [xml]$e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
        Write-Output ("  {0}  总耗时 {1:N1} 秒" -f $e.TimeCreated, ([double]$d['BootTime']/1000))
    }
} catch { Write-Output ("  读取失败: {0}" -f $_.Exception.Message) }

Sec '内存占用最高的 10 个进程'
try {
    Get-Process | Sort-Object WorkingSet64 -Descending | Select-Object -First 10 | ForEach-Object {
        Write-Output ("  {0,-28} {1,8:N0} MB" -f $_.ProcessName, ($_.WorkingSet64/1MB))
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '开机自启项'
try {
    $paths = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
    )
    foreach ($p in $paths) {
        if (Test-Path $p) {
            Write-Output ("  [{0}]" -f $p)
            $k = Get-ItemProperty -Path $p -ErrorAction SilentlyContinue
            $k.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
                Write-Output ("    {0,-22} = {1}" -f $_.Name, ("$($_.Value)".Substring(0, [Math]::Min(70, "$($_.Value)".Length))))
            }
        }
    }
    $sf = @("$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup",
            "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\Startup")
    foreach ($s in $sf) {
        if (Test-Path $s) {
            $f = @(Get-ChildItem $s -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' })
            if ($f.Count) {
                Write-Output ("  [启动文件夹] {0}" -f $s)
                $f | ForEach-Object { Write-Output ("    {0}" -f $_.Name) }
            }
        }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '可能拖慢老机器的服务'
try {
    foreach ($n in @('wuauserv','BITS','SysMain','WSearch','WinDefend','DiagTrack','dmwappushservice','MapsBroker','Fax','RemoteRegistry','Spooler')) {
        $s = Get-Service -Name $n -ErrorAction SilentlyContinue
        if ($s) { Write-Output ("  {0,-22} {1,-9} 启动类型={2}" -f $s.Name, $s.Status, $s.StartType) }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec 'Windows 更新状态（用户说它一直在尝试更新）'
try {
    Write-Output ("  wuauserv  : {0}" -f (Get-Service wuauserv).Status)
    $sr = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -ErrorAction SilentlyContinue
    if ($sr) { Write-Output ("  组策略    : NoAutoUpdate={0} AUOptions={1}" -f $sr.NoAutoUpdate, $sr.AUOptions) }
    else { Write-Output '  组策略    : 未配置' }
    $pf = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired' -ErrorAction SilentlyContinue
    Write-Output ("  等待重启  : {0}" -f ([bool]$pf))
    Write-Output '  最近安装的补丁:'
    Get-CimInstance Win32_QuickFixEngineering -ErrorAction SilentlyContinue |
        Sort-Object InstalledOn -Descending | Select-Object -First 5 |
        ForEach-Object { Write-Output ("    {0}  {1}" -f $_.HotFixID, $_.InstalledOn) }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '电源计划 / 视觉效果'
try {
    Write-Output ("  当前电源计划: {0}" -f ((powercfg /getactivescheme) -join ''))
    $vfx = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -ErrorAction SilentlyContinue
    Write-Output ("  视觉效果    : VisualFXSetting={0}  (0=让Windows选择 1=最佳外观 2=最佳性能 3=自定义)" -f $vfx.VisualFXSetting)
    $tp = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management' -ErrorAction SilentlyContinue
    Write-Output ("  页面文件    : PagingFiles={0}" -f ($tp.PagingFiles -join ' '))
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '垃圾文件体积'
try {
    foreach ($p in @("$env:SystemRoot\Temp", $env:TEMP, "$env:SystemRoot\SoftwareDistribution\Download", "$env:SystemRoot\Prefetch", "$env:LOCALAPPDATA\CrashDumps")) {
        if (Test-Path $p) {
            $sz = (Get-ChildItem $p -Recurse -Force -File -ErrorAction SilentlyContinue |
                   Measure-Object -Property Length -Sum).Sum
            $cnt = (Get-ChildItem $p -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object).Count
            Write-Output ("  {0,-58} {1,8:N1} MB  ({2} 个文件)" -f $p, ($sz/1MB), $cnt)
        }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '安全软件 / 其他'
try {
    $d = Get-MpComputerStatus -ErrorAction SilentlyContinue
    if ($d) {
        Write-Output ("  Defender 实时防护 : {0}" -f $d.RealTimeProtectionEnabled)
        Write-Output ("  上次快速扫描     : {0}" -f $d.QuickScanStartTime)
    } else { Write-Output '  Defender : 不可用（可能已被第三方杀软接管）' }
    Write-Output ("  已安装程序数量   : {0}" -f (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue | Where-Object DisplayName | Measure-Object).Count)
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '网卡'
try {
    Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object Status -eq 'Up' | ForEach-Object {
        $ip = (Get-NetIPAddress -InterfaceIndex $_.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress
        Write-Output ("  {0,-30} {1,-10} {2}" -f $_.Name, $_.LinkSpeed, $ip)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Write-Output ''
Write-Output '===== 体检结束 ====='
