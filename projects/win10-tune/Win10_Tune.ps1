<#
=====================================================================
  Win10 老机器 体检 / 优化 脚本
=====================================================================
  用法（在目标电脑上以管理员身份运行）：
    .\Win10_Tune.ps1 -Report                  只体检，不改任何设置（默认行为）
    .\Win10_Tune.ps1 -Optimize                体检 + 执行优化（先自动创建还原点）
    .\Win10_Tune.ps1 -Optimize -Aggressive    再额外做深度清理 / 关索引 / 关休眠

  设计原则：
    * 默认只读。不加 -Optimize 绝不改任何东西。
    * 改之前先建系统还原点，并把每一步写进日志，方便回滚。
    * 不做危险动作：不动 Windows Update 本体、不删用户文件、不动分区。
    * 所有报告/日志写到桌面，方便你直接发回来看。

  作者：WorkBuddy AI  ·  适配：Windows 10 (PowerShell 5.1 兼容)
=====================================================================
#>

[CmdletBinding()]
param(
    [switch]$Report,
    [switch]$Optimize,
    [switch]$Aggressive
)

$ErrorActionPreference = 'Continue'

# ---------- 控制台中文编码（cp936，避免乱码） ----------
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

# ---------- 自提权 ----------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "需要管理员权限，正在申请提权..." -ForegroundColor Yellow
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"")
    if ($Report)     { $argList += '-Report' }
    if ($Optimize)   { $argList += '-Optimize' }
    if ($Aggressive) { $argList += '-Aggressive' }
    try {
        Start-Process -FilePath 'powershell.exe' -ArgumentList $argList -Verb RunAs
    } catch {
        Write-Host "提权失败，请右键脚本 -> 以管理员身份运行。" -ForegroundColor Red
        Read-Host "按回车退出"
    }
    exit
}

# 默认动作：只体检
if (-not $Report -and -not $Optimize) { $Report = $true }

$stamp     = Get-Date -Format 'yyyyMMdd_HHmmss'
$desktop   = [Environment]::GetFolderPath('Desktop')
$reportTxt = Join-Path $desktop "Win10体检报告_$stamp.txt"
$logTxt    = Join-Path $desktop "Win10优化日志_$stamp.txt"

$script:LogLines    = New-Object System.Collections.Generic.List[string]
$script:ReportLines = New-Object System.Collections.Generic.List[string]
$script:ChangeCount = 0

function Log {
    param([string]$Msg, [string]$Color = 'Gray')
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Msg
    $script:LogLines.Add($line) | Out-Null
    Write-Host $line -ForegroundColor $Color
}
function Rep {
    param([string]$Msg = '')
    $script:ReportLines.Add($Msg) | Out-Null
    Write-Host $Msg
}
function Head {
    param([string]$Msg)
    $bar = '=' * 64
    Rep ''
    Rep $bar
    Rep ("  " + $Msg)
    Rep $bar
}

# 写注册表（键不存在则创建）
function Set-Reg {
    param([string]$Path, [string]$Name, $Value, [string]$Type = 'DWord')
    try {
        if (-not (Test-Path $Path)) { New-Item -Path $Path -Force | Out-Null }
        Set-ItemProperty -Path $Path -Name $Name -Value $Value -Type $Type -Force -ErrorAction Stop
        $script:ChangeCount++
        Log ("注册表  {0}  ->  {1} = {2}" -f ($Path -replace '^HKCU:\\|^HKLM:\\', ''), $Name, $Value) 'DarkGray'
    } catch {
        Log ("注册表写入失败：{0} \ {1}  ({2})" -f $Path, $Name, $_.Exception.Message) 'Red'
    }
}

# 停用并禁用服务
function Dis-Service {
    param([string]$Name, [string]$Reason = '')
    try {
        $svc = Get-Service -Name $Name -ErrorAction Stop
        if ($svc.Status -ne 'Stopped') { Stop-Service -Name $Name -Force -ErrorAction SilentlyContinue }
        Set-Service  -Name $Name -StartupType Disabled -ErrorAction Stop
        $script:ChangeCount++
        Log ("服务  {0}  ->  已停止并禁用 {1}" -f $Name, $Reason) 'DarkGray'
    } catch {
        Log ("服务处理失败：{0}  ({1})" -f $Name, $_.Exception.Message) 'Red'
    }
}

Write-Host ''
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host '        Win10 老机器  体检 / 优化' -ForegroundColor Cyan
Write-Host ("        模式：" + $(if ($Optimize) { '体检 + 执行优化' } else { '仅体检（不改设置）' }) + $(if ($Aggressive) { ' + 深度清理' } else { '' })) -ForegroundColor Cyan
Write-Host '==============================================================' -ForegroundColor Cyan
Write-Host ''

# =====================================================================
#  第一部分：体检（只读）
# =====================================================================
Head '一、硬件与系统概况'

$os   = Get-CimInstance Win32_OperatingSystem
$cs   = Get-CimInstance Win32_ComputerSystem
$cpu  = Get-CimInstance Win32_Processor | Select-Object -First 1

Rep ("操作系统      : {0}  (Build {1})" -f $os.Caption, $os.BuildNumber)
Rep ("计算机名      : {0}" -f $cs.Name)
Rep ("CPU           : {0}" -f ($cpu.Name -replace '\s+', ' ').Trim())
Rep ("              核心 {0} 核 / {1} 线程，基准 {2} MHz" -f $cpu.NumberOfCores, $cpu.NumberOfLogicalProcessors, $cpu.MaxClockSpeed)

$ramGB = [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
Rep ("内存          : {0} GB" -f $ramGB)
try {
    $slots = Get-CimInstance Win32_PhysicalMemory -ErrorAction Stop
    foreach ($m in $slots) {
        Rep ("               插槽 {0} : {1} GB  {2} MHz" -f $m.DeviceLocator, [math]::Round($m.Capacity / 1GB, 0), $m.Speed)
    }
} catch {}

# 显卡
try {
    $gpus = Get-CimInstance Win32_VideoController -ErrorAction Stop | Where-Object { $_.Name -notmatch 'Basic|Remote' }
    foreach ($g in $gpus) { Rep ("显卡          : {0}" -f $g.Name) }
} catch {}

# 磁盘类型（关键）
$hasHDD = $false
$hasSSD = $false
Rep ''
Rep '--- 硬盘 ---'
try {
    $pd = Get-PhysicalDisk -ErrorAction Stop
    foreach ($d in $pd) {
        $media = $d.MediaType
        if ($media -eq 'HDD') { $hasHDD = $true }
        if ($media -eq 'SSD') { $hasSSD = $true }
        Rep ("  {0,-28} {1,-6} {2,6} GB   健康:{3}" -f $d.FriendlyName, $media, [math]::Round($d.Size / 1GB, 0), $d.HealthStatus)
    }
} catch {
    Rep '  （无法读取物理磁盘信息，改用备用方式）'
    try {
        Get-CimInstance Win32_DiskDrive | ForEach-Object {
            Rep ("  {0}  {1} GB" -f $_.Model, [math]::Round($_.Size / 1GB, 0))
        }
    } catch {}
}

# 分区剩余空间
Rep ''
Rep '--- 分区空间 ---'
try {
    Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | ForEach-Object {
        $pct = if ($_.Size -gt 0) { [math]::Round(100 * $_.FreeSpace / $_.Size, 0) } else { 0 }
        Rep ("  {0}  总 {1} GB / 剩余 {2} GB ({3}%)" -f $_.DeviceID, [math]::Round($_.Size / 1GB, 0), [math]::Round($_.FreeSpace / 1GB, 0), $pct)
        $script:C_FreePct = if ($_.DeviceID -eq 'C:') { $pct } else { $script:C_FreePct }
    }
} catch {}

# 页面文件 / 虚拟内存
Rep ''
try {
    $pf = Get-CimInstance Win32_PageFileUsage -ErrorAction Stop
    foreach ($p in $pf) {
        Rep ("虚拟内存      : {0}  已分配 {1} MB  当前使用 {2} MB" -f $p.Name, $p.AllocatedBaseSize, $p.CurrentUsage)
    }
} catch { Rep '虚拟内存      : 读取失败' }

# 电源计划
Rep ''
try {
    $pp = powercfg /getactivescheme
    Rep ("当前电源计划  : {0}" -f $pp)
} catch {}

# 开机耗时
Rep ''
try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 5 -ErrorAction Stop
    Rep '--- 最近几次开机耗时 ---'
    foreach ($e in $ev) {
        if ($e.Message -match 'Boot Duration\s*:\s*(\d+)') {
            Rep ("  {0}   {1:N1} 秒" -f $e.TimeCreated.ToString('MM-dd HH:mm'), ([int]$matches[1] / 1000))
        }
    }
} catch {
    Rep '--- 开机耗时：无数据（该诊断日志未启用，正常现象）---'
}

# 当前占用最高的进程
Head '二、当前占用最高的进程（内存）'
try {
    Get-Process | Sort-Object WS -Descending | Select-Object -First 15 | ForEach-Object {
        Rep ("  {0,-30} {1,8} MB" -f $_.ProcessName, [math]::Round($_.WS / 1MB, 0))
    }
} catch {}

# 开机启动项
Head '三、开机启动项'
try {
    $sc = Get-CimInstance Win32_StartupCommand | Select-Object Name, Command, Location, User
    if ($sc) {
        foreach ($s in $sc) {
            Rep ("  [{0}]  {1}" -f $s.Location, $s.Name)
        }
        Rep ("  ---- 共 {0} 项 ----" -f $sc.Count)
    } else { Rep '  （未读取到启动项）' }
} catch {}

# 常见"拖慢项"现状
Head '四、常见拖慢项当前状态'
function Show-Svc {
    param([string]$Name, [string]$Label)
    try {
        $s = Get-Service -Name $Name -ErrorAction Stop
        Rep ("  {0,-34} {1,-9} {2}" -f $Label, $s.Status, $s.StartType)
    } catch {
        Rep ("  {0,-34} 不存在" -f $Label)
    }
}
Show-Svc 'DiagTrack'          '遥测 DiagTrack'
Show-Svc 'dmwappushservice'   '遥测 dmwappushservice'
Show-Svc 'SysMain'            'SysMain (Superfetch)'
Show-Svc 'WSearch'            'Windows Search 索引'
Show-Svc 'XblAuthManager'     'Xbox 相关服务'
Show-Svc 'WMPNetworkSvc'      'WMP 网络共享'

try {
    $fx = (Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' -Name VisualFXSetting -ErrorAction SilentlyContinue).VisualFXSetting
    $fxTxt = switch ($fx) { 1 {'让Windows选择'} 2 {'调整为最佳性能'} 3 {'自定义'} default {'默认(未设置)'} }
    Rep ("  视觉效果设置                      {0}" -f $fxTxt)
} catch {}
try {
    $g = (Get-ItemProperty 'HKCU:\System\GameConfigStore' -Name GameDVR_Enabled -ErrorAction SilentlyContinue).GameDVR_Enabled
    Rep ("  游戏录制 GameDVR                  {0}" -f $(if ($g -eq 0) { '已关闭' } else { '开启中' }))
} catch {}

# 优化建议
Head '五、针对性建议'
$tips = New-Object System.Collections.Generic.List[string]

if ($hasHDD) {
    $tips.Add('★ 最高优先级：C 盘还是机械硬盘（HDD）。这是老机器最大的瓶颈。')
    $tips.Add('  换一块 SATA 固态硬盘（240G 约 100~200 元）做系统盘，开机时间通常能从 1~2 分钟')
    $tips.Add('  降到 15~25 秒，软件打开速度成倍提升。比任何软件优化都有效。')
} elseif ($hasSSD) {
    $tips.Add('√ 系统盘已是固态硬盘（SSD），硬件基础不错，软件优化能见效。')
}
if ($ramGB -le 4.5) {
    $tips.Add('★ 内存只有 ' + $ramGB + ' GB，偏少。Win10 建议 8 GB 起步。')
    $tips.Add('  若主板有空余插槽，加一条内存是最划算的升级（注意买同代同频，如 DDR3-1600）。')
} elseif ($ramGB -le 8.5) {
    $tips.Add('· 内存 ' + $ramGB + ' GB，基本够用；如果经常同时开很多网页，可考虑加到 16 GB。')
}
if ($script:C_FreePct -ne $null -and $script:C_FreePct -lt 15) {
    $tips.Add('★ C 盘剩余空间不足 15%，会明显拖慢系统。建议清理（本脚本 -Aggressive 可做深度清理）。')
}
if ($cpu.NumberOfCores -le 2) {
    $tips.Add('· CPU 只有 ' + $cpu.NumberOfCores + ' 核，属于较老平台，软件优化只能缓解，不能根治。')
}
$tips.Add('· 日常维护：卸载不用的软件（尤其国产全家桶/多套杀毒）、关掉多余的输入法、')
$tips.Add('  浏览器插件精简、定期清理临时文件。')
$tips.Add('· 若机器仅用于办公/上网，也可考虑直接重装一次干净系统，老机器能明显回春。')

foreach ($t in $tips) { Rep $t }

# 写报告
Head '报告已生成'
try {
    $script:ReportLines | Out-File -FilePath $reportTxt -Encoding UTF8
    Rep ("  体检报告：{0}" -f $reportTxt)
} catch {
    Rep ("  报告写入失败：{0}" -f $_.Exception.Message)
}

# =====================================================================
#  第二部分：优化（只有 -Optimize 才执行）
# =====================================================================
if (-not $Optimize) {
    Write-Host ''
    Write-Host '当前为【仅体检】模式，未改动任何设置。' -ForegroundColor Yellow
    Write-Host '确认报告没问题后，可再运行： .\Win10_Tune.ps1 -Optimize' -ForegroundColor Yellow
    Write-Host ''
    Read-Host '按回车退出'
    exit 0
}

Head '六、开始执行优化'
Log '=========== 优化开始 ===========' 'Cyan'

# ---- 0. 先创建系统还原点 ----
Log '创建系统还原点（失败不影响后续，但建议有）...' 'Yellow'
try {
    Enable-ComputerRestore -Drive "$env:SystemDrive\" -ErrorAction SilentlyContinue
    Checkpoint-Computer -Description "Win10_Tune 优化前备份" -RestorePointType MODIFY_SETTINGS -ErrorAction Stop
    Log '还原点创建成功。' 'Green'
} catch {
    Log ("还原点创建失败：{0}" -f $_.Exception.Message) 'Yellow'
    Log '（系统保护未开启，或 24 小时内已创建过。可先手动开启“系统保护”再重试。）' 'Yellow'
}

# ---- 1. 视觉特效 -> 最佳性能 ----
Log '--- 1. 视觉特效：调整为最佳性能 ---' 'Cyan'
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' 'VisualFXSetting' 2
Set-Reg 'HKCU:\Control Panel\Desktop' 'DragFullWindows' '0' 'String'
Set-Reg 'HKCU:\Control Panel\Desktop' 'MenuShowDelay' '0' 'String'
Set-Reg 'HKCU:\Control Panel\Desktop\WindowMetrics' 'MinAnimate' '0' 'String'
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' 'TaskbarAnimations' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' 'ListviewAlphaSelect' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced' 'ListviewShadow' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\DWM' 'EnableAeroPeek' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\DWM' 'AlwaysHibernateThumbnails' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' 'EnableTransparency' 0

# ---- 2. 电源计划 -> 高性能 ----
Log '--- 2. 电源计划：切换为高性能 ---' 'Cyan'
try {
    powercfg /setactive SCHEME_MAX | Out-Null
    $script:ChangeCount++
    Log '电源计划已设为 高性能（SCHEME_MAX）' 'DarkGray'
} catch { Log ("电源计划切换失败：{0}" -f $_.Exception.Message) 'Red' }

# ---- 3. 关闭遥测与诊断 ----
Log '--- 3. 关闭遥测 / 诊断数据 ---' 'Cyan'
Set-Reg 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DataCollection' 'AllowTelemetry' 0
Dis-Service 'DiagTrack'        '(遥测上传，纯后台消耗)'
Dis-Service 'dmwappushservice' '(WAP 推送，遥测配套)'

# ---- 4. 关闭游戏录制 / Xbox ----
Log '--- 4. 关闭游戏录制与 Xbox 后台服务 ---' 'Cyan'
Set-Reg 'HKCU:\System\GameConfigStore' 'GameDVR_Enabled' 0
Set-Reg 'HKCU:\System\GameConfigStore' 'GameDVR_FSEBehaviorMode' 2
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\GameDVR' 'AppCaptureEnabled' 0
Set-Reg 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\GameDVR' 'AllowGameDVR' 0
Dis-Service 'XblAuthManager' '(Xbox 身份验证)'
Dis-Service 'XblGameSave'    '(Xbox 云存档)'
Dis-Service 'XboxNetApiSvc'  '(Xbox 网络)'
Dis-Service 'XboxGipSvc'     '(Xbox 配件)'

# ---- 5. 关闭 Cortana ----
Log '--- 5. 关闭 Cortana ---' 'Cyan'
Set-Reg 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\Windows Search' 'AllowCortana' 0

# ---- 6. 关闭更新 P2P 传递优化 ----
Log '--- 6. 关闭 Windows 更新的 P2P 上传 ---' 'Cyan'
Set-Reg 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization' 'DODownloadMode' 0

# ---- 7. 关闭后台应用 ----
Log '--- 7. 关闭“后台应用”与推荐推送 ---' 'Cyan'
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications' 'GlobalUserDisabled' 1
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager' 'SubscribedContent-338388Enabled' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager' 'SubscribedContent-338389Enabled' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager' 'SystemPaneSuggestionsEnabled' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager' 'SoftLandingEnabled' 0
Set-Reg 'HKCU:\Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager' 'SilentInstalledAppsEnabled' 0

# ---- 8. 关闭无用服务（保守清单）----
Log '--- 8. 关闭确定无用的服务 ---' 'Cyan'
Dis-Service 'MapsBroker'     '(地图离线下载)'
Dis-Service 'RetailDemo'     '(商店演示模式)'
Dis-Service 'WMPNetworkSvc'  '(WMP 媒体共享)'
Dis-Service 'Fax'            '(传真，基本没人用)'
Dis-Service 'RemoteRegistry' '(远程注册表，安全隐患)'

# ---- 9. SysMain：SSD 才关 ----
Log '--- 9. SysMain（Superfetch）---' 'Cyan'
if ($hasSSD -and -not $hasHDD) {
    Dis-Service 'SysMain' '(系统盘是 SSD，此项无收益且占内存)'
} elseif ($hasHDD) {
    Log '检测到机械硬盘，保留 SysMain（它能预读加速 HDD，关掉反而更慢）。' 'Yellow'
} else {
    Log '磁盘类型未识别，保守起见保留 SysMain。' 'Yellow'
}

# ---- 10. 清理临时文件 ----
Log '--- 10. 清理临时文件 ---' 'Cyan'
$before = 0
$paths = @("$env:TEMP", 'C:\Windows\Temp', 'C:\Windows\SoftwareDistribution\Download')
foreach ($p in $paths) {
    if (Test-Path $p) {
        try {
            $sz = (Get-ChildItem $p -Recurse -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
            Get-ChildItem $p -Recurse -Force -ErrorAction SilentlyContinue |
                Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
            $before += [int64]$sz
            Log ("已清理 {0}" -f $p) 'DarkGray'
        } catch { Log ("清理失败 {0}" -f $p) 'Red' }
    }
}
Log ("临时文件释放约 {0} MB" -f [math]::Round($before / 1MB, 0)) 'Green'

# ---- 11. 组件清理 ----
Log '--- 11. 清理 WinSxS 组件（较慢，请耐心）---' 'Cyan'
try {
    if ($Aggressive) {
        Log '深度模式：DISM /StartComponentCleanup /ResetBase（之后无法卸载已装更新）' 'Yellow'
        & Dism.exe /Online /Cleanup-Image /StartComponentCleanup /ResetBase | Out-Null
    } else {
        & Dism.exe /Online /Cleanup-Image /StartComponentCleanup | Out-Null
    }
    Log '组件清理完成。' 'Green'
} catch { Log ("组件清理失败：{0}" -f $_.Exception.Message) 'Red' }

# ---- 12. 深度模式附加项 ----
if ($Aggressive) {
    Log '--- 12. 深度模式附加项 ---' 'Cyan'
    Dis-Service 'WSearch' '(Windows 搜索索引——老机械盘上很拖，代价是开始菜单搜索变慢)' 
    try {
        powercfg /h off | Out-Null
        $script:ChangeCount++
        Log '已关闭休眠，释放 C 盘约 内存大小 的空间（同时关闭了快速启动）。' 'DarkGray'
    } catch { Log '关闭休眠失败。' 'Red' }
}

# ---- 完成 ----
Head '七、优化完成'
Rep ("共执行 {0} 项改动。" -f $script:ChangeCount)
Rep ''
Rep '建议现在【重启一次】让设置生效。'
Rep ''
Rep '想回退：控制面板 -> 恢复 -> 打开系统还原，选择 "Win10_Tune 优化前备份"。'

try {
    $script:ReportLines | Out-File -FilePath $reportTxt -Encoding UTF8
    $script:LogLines    | Out-File -FilePath $logTxt    -Encoding UTF8
    Write-Host ''
    Write-Host ("体检报告：{0}" -f $reportTxt) -ForegroundColor Green
    Write-Host ("优化日志：{0}" -f $logTxt)    -ForegroundColor Green
} catch {}

Write-Host ''
Write-Host '把桌面上这两个 txt 文件发回来，我可以看具体效果、再针对调整。' -ForegroundColor Cyan
Read-Host '按回车退出'
