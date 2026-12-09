<#
=====================================================================
  老机器优化（可回滚）
=====================================================================
  针对：HP Pavilion g4 / i3-2330M / 10GB / BR120G SSD / Win10 IoT LTSC
  由 WorkBuddy 通过 SSH 执行，需要管理员。

  【安全设计】
    * 改任何东西之前，先把原始状态存到 _backup\ 下（注册表 + 服务启动类型）
    * 同时生成 _backup\undo_<时间戳>.ps1，一键还原
    * 只做"可逆"的调整：不改驱动文件、不卸载软件、不动 Defender、
      不动打印机服务（这台机器装着 HP LaserJet 1020）
    * 每一步各自 try/catch，一步失败不影响其它步骤
    * 全程写日志到 _logs\optimize_<时间戳>.log

  用法：
    -DryRun    只打印将要做什么，不实际修改（推荐先跑这个）
=====================================================================
#>

[CmdletBinding()]
param(
    [switch]$DryRun,
    [string]$LogRoot
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

# ---------- 目录兜底 ----------
function Resolve-Dir {
    param([string]$EnvName, [string]$Folder, [string]$Default)
    $v = $null
    if ($EnvName) { try { $v = [Environment]::GetEnvironmentVariable($EnvName) } catch {} }
    if (-not $v -and $Folder) { try { $v = [Environment]::GetFolderPath($Folder) } catch {} }
    if (-not $v) { $v = $Default }
    return $v
}
$progData = Resolve-Dir 'ProgramData' 'CommonApplicationData' 'C:\ProgramData'

if (-not $LogRoot) {
    if ($PSScriptRoot) { $LogRoot = $PSScriptRoot } else { $LogRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
}
$logDir = Join-Path $LogRoot '_logs'
$bakDir = Join-Path $LogRoot '_backup'
try { if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null } } catch {}
try { if (-not (Test-Path $bakDir)) { New-Item -ItemType Directory -Path $bakDir -Force | Out-Null } } catch {}

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$logFile = Join-Path $logDir "optimize_$stamp.log"
$logLatest = Join-Path $logDir 'optimize_latest.log'
$undoFile = Join-Path $bakDir "undo_$stamp.ps1"

$script:sw = $null
try {
    $enc = New-Object System.Text.UTF8Encoding($true)
    $fs = New-Object System.IO.FileStream($logFile, [System.IO.FileMode]::Create, [System.IO.FileAccess]::Write, [System.IO.FileShare]::ReadWrite)
    $script:sw = New-Object System.IO.StreamWriter($fs, $enc)
    $script:sw.AutoFlush = $true
} catch {}

function Say { param([string]$m = '', [string]$c = 'Gray')
    if ($script:sw) { try { $script:sw.WriteLine($m) } catch {} }
    Write-Host $m -ForegroundColor $c
}
function Log { param([string]$m, [string]$c = 'Gray') Say ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $m) $c }
function Head { param([string]$m) Say ''; Say ('=' * 68) 'Cyan'; Say "  $m" 'Cyan'; Say ('=' * 68) 'Cyan' }

$script:Changed = New-Object System.Collections.Generic.List[string]
$script:Undo = New-Object System.Collections.Generic.List[string]
$script:Skipped = New-Object System.Collections.Generic.List[string]

function Mark {
    param([string]$What, [string]$UndoLine)
    $script:Changed.Add($What) | Out-Null
    if ($UndoLine) { $script:Undo.Add($UndoLine) | Out-Null }
}

# =====================================================================
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

Head '老机器优化'
Say ("  时间     : {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Say ("  主机     : {0}" -f [Environment]::MachineName)
Say ("  管理员   : {0}" -f $isAdmin)
Say ("  模式     : {0}" -f $(if ($DryRun) { '演练（不改任何东西）' } else { '实际执行' }))
Say ("  日志     : {0}" -f $logFile)
Say ("  回滚脚本 : {0}" -f $undoFile)

if (-not $isAdmin) {
    Say ''
    Log '!!! 不是管理员，无法修改服务/注册表。请用管理员身份运行。 !!!' 'Red'
    if ($script:sw) { $script:sw.Dispose() }
    exit 1
}

# 回滚脚本头
$undoHead = @'
# 由 optimize.ps1 自动生成的一键回滚脚本
# 用法：以管理员身份运行  powershell -ExecutionPolicy Bypass -File <本文件>
$ErrorActionPreference = 'Continue'
Write-Host '正在还原...' -ForegroundColor Yellow
'@

# =====================================================================
Head '0. 修改前的现状（留档）'
# =====================================================================
$before = [ordered]@{}
try {
    $os = Get-CimInstance Win32_OperatingSystem
    $cs = Get-CimInstance Win32_ComputerSystem
    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    $before['CPU'] = $cpu.Name
    $before['RAM_GB'] = [math]::Round($cs.TotalPhysicalMemory / 1GB, 2)
    $before['OS'] = $os.Caption
    $before['BootTime_LastSeconds'] = $null
    $hb = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -ErrorAction SilentlyContinue
    $before['HiberbootEnabled'] = $hb.HiberbootEnabled
    $ev = @(Get-WinEvent -LogName 'Microsoft-Windows-Diagnostics-Performance/Operational' -MaxEvents 200 -ErrorAction SilentlyContinue |
            Where-Object { $_.Id -eq 100 } | Select-Object -First 1)
    if ($ev.Count) {
        $x = [xml]$ev[0].ToXml()
        foreach ($n in $x.Event.EventData.Data) {
            if ($n.Name -eq 'BootTime') { $before['BootTime_LastSeconds'] = [math]::Round([double]$n.'#text' / 1000, 1) }
        }
    }
} catch {}
foreach ($k in $before.Keys) { Say ("  {0,-24} = {1}" -f $k, $before[$k]) }
Log ("快速启动(HiberbootEnabled) = {0}  (1=开)" -f $before['HiberbootEnabled'])

try {
    $beforeFile = Join-Path $bakDir "before_$stamp.json"
    ($before | ConvertTo-Json) | Out-File -FilePath $beforeFile -Encoding UTF8
    Log ("现状已存档: {0}" -f $beforeFile) 'Gray'
} catch {}

# 已安装程序清单（顺带做个盘点，便于发现可疑的第三方软件）
try {
    $apps = @(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
                              'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue |
             Where-Object { $_.DisplayName } | Select-Object -ExpandProperty DisplayName -Unique | Sort-Object)
    Log ("已安装程序 {0} 个：" -f $apps.Count)
    foreach ($a in $apps) { Say ("    {0}" -f $a) 'DarkGray' }
} catch {}

# =====================================================================
Head '1. 禁用多余的开机自启项'
# =====================================================================
# 用 StartupApproved（任务管理器"启动"页用的同一套机制），完全可逆。

function Disable-Startup {
    param([string]$Hive, [string]$SubKey, [string]$Name, [string]$Why)
    $appKey = "{0}:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\{1}" -f $Hive, $SubKey
    try {
        if (-not (Test-Path $appKey)) { New-Item -Path $appKey -Force | Out-Null }
        $old = (Get-ItemProperty -Path $appKey -Name $Name -ErrorAction SilentlyContinue).$Name
        $oldHex = ''
        if ($old) { $oldHex = ($old | ForEach-Object { $_.ToString('x2') }) -join '' }

        if ($DryRun) {
            Log ("  [演练] 将禁用 {0}\{1}  ({2})" -f $Hive, $Name, $Why) 'Yellow'
            return
        }

        $bytes = New-Object byte[] 12
        $bytes[0] = 3                                   # 3 = 已禁用
        $ft = [BitConverter]::GetBytes((Get-Date).ToFileTime())
        [Array]::Copy($ft, 0, $bytes, 4, 8)
        Set-ItemProperty -Path $appKey -Name $Name -Value $bytes -Type Binary -Force -ErrorAction Stop

        Log ("  已禁用 {0}\{1}  ({2})" -f $Hive, $Name, $Why) 'Green'
        Mark ("启动项 {0}\{1}" -f $Hive, $Name) ("Remove-ItemProperty -Path '{0}' -Name '{1}' -ErrorAction SilentlyContinue" -f $appKey, $Name)
    } catch {
        Log ("  禁用 {0} 失败: {1}" -f $Name, $_.Exception.Message) 'Red'
    }
}

$runHKCU = 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
$runHKLM = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
$runLM32 = 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run'

# 先列出来（含"当前是否存在"），再决定
Say '  当前自启项：'
foreach ($p in @($runHKCU, $runHKLM, $runLM32)) {
    if (Test-Path $p) {
        $k = Get-ItemProperty $p -ErrorAction SilentlyContinue
        $k.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
            Say ("    {0,-22} {1}" -f $_.Name, ("$($_.Value)".Substring(0, [Math]::Min(60, "$($_.Value)".Length)))) 'DarkGray'
        }
    }
}
Say ''

# 明确不需要开机自启的（点了才用，不影响功能）
Disable-Startup -Hive 'HKCU' -SubKey 'Run' -Name 'Steam'                -Why '游戏平台，点了才用'
Disable-Startup -Hive 'HKCU' -SubKey 'Run' -Name 'cloudmusic'           -Why '网易云音乐，点了才用'
Disable-Startup -Hive 'HKCU' -SubKey 'Run' -Name 'Microsoft Edge Update' -Why '离线机器上的更新器'
Disable-Startup -Hive 'HKLM' -SubKey 'Run32' -Name 'StartCCC'           -Why 'AMD 显卡控制中心，不必开机常驻'

# 名字带随机后缀的 Edge 自启，单独找
try {
    $k = Get-ItemProperty $runHKCU -ErrorAction SilentlyContinue
    $k.PSObject.Properties | Where-Object { $_.Name -like 'MicrosoftEdgeAutoLaunch_*' } | ForEach-Object {
        Disable-Startup -Hive 'HKCU' -SubKey 'Run' -Name $_.Name -Why 'Edge 开机自启'
    }
} catch {}

# 这几个故意不动，写清楚为什么
Say ''
Log '以下自启项【故意保留】，原因如下：' 'Cyan'
foreach ($s in @(
    @('SecurityHealth',   'Defender 托盘图标，安全相关'),
    @('SynTPEnh',         '触摸板驱动，禁了触摸板手势会失效'),
    @('IgfxTray / HotKeysCmds / Persistence', 'Intel 显卡热键与显示设置，体积小'),
    @('PalmInputStartUp', '你的输入法预加载，属于个人使用习惯'),
    @('OneThingPcLite',   '第三方"一键电脑"类工具，用途不明，不敢替你决定')
)) { Say ("    {0,-40} {1}" -f $s[0], $s[1]) 'DarkGray' }

# =====================================================================
Head '2. 关掉拖慢老机器的服务'
# =====================================================================
$svcPlan = @(
    @{N='ShareMouse Service'; T='Disabled'; Why='程序已被删除，每次开机都启动失败（事件7000）'},
    @{N='SysMain';            T='Disabled'; Why='Superfetch：SSD + 10GB 内存下只增加后台 IO'},
    @{N='WSearch';            T='Disabled'; Why='Windows 搜索索引：双核 CPU 上持续占用，关闭后明显变快'},
    @{N='DiagTrack';          T='Disabled'; Why='遥测上报，离线机器上纯浪费'},
    @{N='MapsBroker';         T='Disabled'; Why='地图服务，本机用不到'},
    @{N='edgeupdate';         T='Disabled'; Why='Edge 更新服务，离线机器上无意义'}
)

foreach ($p in $svcPlan) {
    $svc = Get-Service -Name $p.N -ErrorAction SilentlyContinue
    if (-not $svc) { Log ("  {0} : 不存在，跳过" -f $p.N) 'DarkGray'; continue }
    $oldT = [string]$svc.StartType
    $oldS = [string]$svc.Status
    if ($oldT -eq 'Disabled') { Log ("  {0} : 已经是禁用，跳过" -f $p.N) 'DarkGray'; continue }

    if ($DryRun) {
        Log ("  [演练] 将把 {0} 从 {1} 改为 Disabled  ({2})" -f $p.N, $oldT, $p.Why) 'Yellow'
        continue
    }
    try {
        if ($oldS -eq 'Running') { Stop-Service -Name $p.N -Force -ErrorAction SilentlyContinue }
        Set-Service -Name $p.N -StartupType Disabled -ErrorAction Stop
        Log ("  {0} : {1} -> Disabled  ({2})" -f $p.N, $oldT, $p.Why) 'Green'
        Mark ("服务 {0}" -f $p.N) ("Set-Service -Name '{0}' -StartupType {1} -ErrorAction SilentlyContinue" -f $p.N, $oldT)
    } catch {
        Log ("  {0} : 失败 {1}" -f $p.N, $_.Exception.Message) 'Red'
    }
}

# 更新相关服务改手动（不彻底禁用 Windows 更新，保留安全余地）
Say ''
Log '把更新相关服务改成"手动"（离线机器上它们会反复重试）：' 'Cyan'
foreach ($n in @('UsoSvc', 'DoSvc')) {
    $svc = Get-Service -Name $n -ErrorAction SilentlyContinue
    if (-not $svc) { continue }
    $oldT = [string]$svc.StartType
    if ($oldT -eq 'Manual') { Log ("  {0} : 已经是手动，跳过" -f $n) 'DarkGray'; continue }
    if ($DryRun) { Log ("  [演练] 将把 {0} 从 {1} 改为 Manual" -f $n, $oldT) 'Yellow'; continue }
    try {
        Set-Service -Name $n -StartupType Manual -ErrorAction Stop
        Log ("  {0} : {1} -> Manual" -f $n, $oldT) 'Green'
        Mark ("服务 {0}" -f $n) ("Set-Service -Name '{0}' -StartupType {1} -ErrorAction SilentlyContinue" -f $n, $oldT)
    } catch { Log ("  {0} : 失败 {1}" -f $n, $_.Exception.Message) 'Red' }
}

Say ''
Log '以下服务【故意不动】：' 'Cyan'
foreach ($s in @(
    @('WinDefend / MDCoreSvc', 'Defender 杀毒，安全底线，绝不动'),
    @('Spooler',               '这台机器装着 HP LaserJet 1020，关了没法打印'),
    @('sshd / ssh-agent',      'WorkBuddy 远程通道，关了就联系不上了'),
    @('SynTPEnhService',       '触摸板'),
    @('oc-supervisord',        'OneThingPcLite 的后台，用途不明，留给你决定')
)) { Say ("    {0,-26} {1}" -f $s[0], $s[1]) 'DarkGray' }

# =====================================================================
Head '3. 失败的引导驱动 dam'
# =====================================================================
# dam.sys = Desktop Activity Moderator，只有支持"现代待机"的机器才需要。
# 这台 2011 年的笔记本不支持，每次开机都报 7026 加载失败。改成禁用即可。
$dam = Get-Service -Name 'dam' -ErrorAction SilentlyContinue
if (-not $dam) { Log '  dam 驱动不存在，跳过。' 'DarkGray' }
elseif ([string]$dam.StartType -eq 'Disabled') { Log '  dam 已经是禁用，跳过。' 'DarkGray' }
else {
    $oldT = [string]$dam.StartType
    if ($DryRun) { Log ("  [演练] 将把 dam 驱动从 {0} 改为 Disabled（消除每次开机的 7026 报错）" -f $oldT) 'Yellow' }
    else {
        try {
            Set-Service -Name 'dam' -StartupType Disabled -ErrorAction Stop
            Log ("  dam : {0} -> Disabled（消除每次开机的 7026 报错）" -f $oldT) 'Green'
            Mark '驱动 dam' ("Set-Service -Name 'dam' -StartupType {0} -ErrorAction SilentlyContinue" -f $oldT)
        } catch { Log ("  dam : 失败 {0}" -f $_.Exception.Message) 'Red' }
    }
}

# =====================================================================
Head '4. 视觉效果改为"最佳性能"'
# =====================================================================
$vfxKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects'
try {
    $cur = (Get-ItemProperty $vfxKey -ErrorAction SilentlyContinue).VisualFXSetting
    if ($cur -eq 2) { Log '  已经是"最佳性能"，跳过。' 'DarkGray' }
    elseif ($DryRun) { Log ("  [演练] 将把 VisualFXSetting 从 {0} 改为 2（最佳性能）" -f $cur) 'Yellow' }
    else {
        if (-not (Test-Path $vfxKey)) { New-Item -Path $vfxKey -Force | Out-Null }
        Set-ItemProperty -Path $vfxKey -Name 'VisualFXSetting' -Value 2 -Type DWord -Force -ErrorAction Stop
        Log ("  VisualFXSetting : {0} -> 2（最佳性能）" -f $cur) 'Green'
        $undoVal = if ($null -eq $cur) { "Remove-ItemProperty -Path '$vfxKey' -Name 'VisualFXSetting' -ErrorAction SilentlyContinue" } else { "Set-ItemProperty -Path '$vfxKey' -Name 'VisualFXSetting' -Value $cur -Type DWord -Force" }
        Mark '视觉效果' $undoVal
    }
} catch { Log ("  视觉效果设置失败: {0}" -f $_.Exception.Message) 'Red' }

# =====================================================================
Head '5. 清理垃圾文件'
# =====================================================================
$targets = @(
    @{P = (Join-Path $env:SystemRoot 'Temp');                    D = 0; N = '系统 Temp'},
    @{P = $env:TEMP;                                             D = 1; N = '用户 Temp（只删 1 天前的）'},
    @{P = (Join-Path $env:SystemRoot 'SoftwareDistribution\Download'); D = 0; N = '更新下载缓存'}
)
foreach ($t in $targets) {
    if (-not (Test-Path $t.P)) { continue }
    $cut = (Get-Date).AddDays(-$t.D)
    $files = @(Get-ChildItem $t.P -Recurse -Force -File -ErrorAction SilentlyContinue |
               Where-Object { $_.LastWriteTime -lt $cut })
    $sz = ($files | Measure-Object -Property Length -Sum).Sum
    if (-not $sz) { $sz = 0 }
    if ($DryRun) {
        Log ("  [演练] 将清理 {0}：{1} 个文件，{2:N1} MB" -f $t.N, $files.Count, ($sz/1MB)) 'Yellow'
        continue
    }
    $ok = 0
    foreach ($f in $files) {
        try { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction Stop; $ok++ } catch {}
    }
    Log ("  清理 {0}：删除 {1}/{2} 个文件，释放 {3:N1} MB（占用中的自动跳过）" -f $t.N, $ok, $files.Count, ($sz/1MB)) 'Green'
}
Log '  不清 Prefetch：清了反而会让下次开机变慢（要重新建立预读数据）。' 'Gray'

# =====================================================================
Head '6. 结果'
# =====================================================================
Say ''
Log ("共修改 {0} 项：" -f $script:Changed.Count) 'Cyan'
foreach ($c in $script:Changed) { Say ("    + {0}" -f $c) 'Green' }

if ($DryRun) {
    Say ''
    Log '这是演练模式，上面这些都没有真正执行。' 'Yellow'
} else {
    # 生成回滚脚本
    try {
        $sb = New-Object System.Text.StringBuilder
        [void]$sb.AppendLine($undoHead)
        foreach ($u in $script:Undo) { [void]$sb.AppendLine($u) }
        [void]$sb.AppendLine("Write-Host '还原完成。建议重启一次。' -ForegroundColor Green")
        $sb.ToString() | Out-File -FilePath $undoFile -Encoding UTF8
        Say ''
        Log ("回滚脚本已生成: {0}" -f $undoFile) 'Cyan'
        Log '想撤销的话，在那台机器上以管理员运行这个 .ps1 即可。' 'Cyan'
    } catch { Log ("生成回滚脚本失败: {0}" -f $_.Exception.Message) 'Red' }
}

Say ''
Say '----- OPT-DONE -----'
if ($script:sw) { try { $script:sw.Flush(); $script:sw.Dispose() } catch {} }
try { Copy-Item -LiteralPath $logFile -Destination $logLatest -Force } catch {}
exit 0
