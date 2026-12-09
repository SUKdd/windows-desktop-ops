<#
=====================================================================
  一次性开启 OpenSSH 服务端（让远端可以 SSH 进来操作本机）
=====================================================================
  在老机器上运行。双击 Run_EnableSSH.bat 即可（会自动提权）。

  参数：
    -Check      只体检，不改任何设置（不需要管理员，也生成日志）
    -Offline    强制离线：不碰 Windows Update，只用同目录本地包
    -EnableRDP  顺便开启远程桌面（3389）

  【日志】每次运行都会在本脚本同目录的 _logs\ 下生成：
        enable_ssh_<类型>_<时间戳>.log   本次完整日志
        enable_ssh_latest.log            永远是最新一次（对方读这个）
        enable_ssh.done                  运行结束标记，含退出码
    日志是逐行实时写盘的，窗口被关掉也留得下。

  卸载： Remove-WindowsCapability -Online -Name OpenSSH.Server~~~~0.0.1.0
=====================================================================
#>

[CmdletBinding()]
param(
    [switch]$EnableRDP,
    [switch]$Offline,
    [switch]$Check,
    [switch]$NoPause,
    [string]$LogRoot
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}
try { $OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

# =====================================================================
# 0a. 关键目录 / 主机名兜底
#     某些受限环境（服务、计划任务、被裁剪的进程）里
#     $env:ProgramFiles / $env:COMPUTERNAME 会是空值，
#     直接 Join-Path 会报"参数是空值"。这里一律走注册表兜底。
# =====================================================================
function Resolve-Dir {
    param([string]$EnvName, [string]$Folder, [string]$Default)
    $v = $null
    if ($EnvName) { try { $v = [Environment]::GetEnvironmentVariable($EnvName) } catch {} }
    if (-not $v -and $Folder) { try { $v = [Environment]::GetFolderPath($Folder) } catch {} }
    if (-not $v) { $v = $Default }
    return $v
}
$progFiles = Resolve-Dir 'ProgramFiles' 'ProgramFiles' 'C:\Program Files'
$sysRoot   = Resolve-Dir 'SystemRoot'   'Windows'      'C:\Windows'
$progData  = Resolve-Dir 'ProgramData'  'CommonApplicationData' 'C:\ProgramData'
$tmpDir    = $env:TEMP
if (-not $tmpDir) { try { $tmpDir = [System.IO.Path]::GetTempPath() } catch {} }
if (-not $tmpDir) { $tmpDir = Join-Path $sysRoot 'Temp' }
$HostName  = $env:COMPUTERNAME
if (-not $HostName) { try { $HostName = [Environment]::MachineName } catch {} }
if (-not $HostName) { $HostName = '未知主机' }
$UserName  = $env:USERNAME
if (-not $UserName) { try { $UserName = [Environment]::UserName } catch {} }
$psExe     = Join-Path $sysRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'

# =====================================================================
# 0. 日志基础设施（必须先于一切，保证出错也留痕）
# =====================================================================
if (-not $LogRoot) {
    if ($PSScriptRoot) { $LogRoot = $PSScriptRoot }
    else { $LogRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
}
$logDir = Join-Path $LogRoot '_logs'
try { if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null } } catch {}

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$tag = 'run'
if ($Check) { $tag = 'check' }

$logFile   = Join-Path $logDir ("enable_ssh_{0}_{1}.log" -f $tag, $stamp)
$logLatest = Join-Path $logDir 'enable_ssh_latest.log'
$doneFile  = Join-Path $logDir 'enable_ssh.done'
$elevFile  = Join-Path $logDir 'enable_ssh.elevating'

$script:sw = $null
try {
    $enc = New-Object System.Text.UTF8Encoding($true)
    $fs  = New-Object System.IO.FileStream($logFile, [System.IO.FileMode]::Create,
                                           [System.IO.FileAccess]::Write,
                                           [System.IO.FileShare]::ReadWrite)
    $script:sw = New-Object System.IO.StreamWriter($fs, $enc)
    $script:sw.AutoFlush = $true
} catch { $script:sw = $null }

if (-not $script:sw) {
    Write-Host ''
    Write-Host '  !! 日志文件写不进去:' -ForegroundColor Red
    Write-Host ("     {0}" -f $logFile) -ForegroundColor Red
    Write-Host '     请确认这个文件夹（网络共享）有写入权限，然后重新运行。' -ForegroundColor Red
    Write-Host ''
}

function Raw {
    param([string]$Msg = '', [string]$Color = 'Gray')
    if ($script:sw) { try { $script:sw.WriteLine($Msg) } catch {} }
    Write-Host $Msg -ForegroundColor $Color
}
function Log {
    param([string]$Msg, [string]$Color = 'Gray')
    Raw ("[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Msg) $Color
}
function Head {
    param([string]$M)
    Raw ''
    Raw ('=' * 64) 'Cyan'
    Raw ("  $M") 'Cyan'
    Raw ('=' * 64) 'Cyan'
}
function CloseLog {
    if ($script:sw) {
        try { $script:sw.Flush(); $script:sw.Dispose() } catch {}
        $script:sw = $null
    }
    try { Copy-Item -LiteralPath $logFile -Destination $logLatest -Force -ErrorAction Stop } catch {}
}
function MarkDone {
    param([int]$Code = 0)
    try {
        $t = @("rc=$Code",
               ("time=" + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')),
               ("log=" + $logFile))
        Set-Content -LiteralPath $doneFile -Value ($t -join "`r`n") -Encoding UTF8
    } catch {}
}

# 兜底：任何未捕获的终止性错误也要留日志
trap {
    try {
        Log ('!!!!!! 未捕获的错误: ' + $_.Exception.Message) 'Red'
        Log ($_.ScriptStackTrace) 'DarkGray'
    } catch {}
    CloseLog
    MarkDone 2
    try { Read-Host '出错了，按回车关闭' } catch {}
    exit 2
}

# =====================================================================
# 1. 自提权
# =====================================================================
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if ((-not $isAdmin) -and (-not $Check)) {
    Raw ''
    Raw '  需要管理员权限，正在弹出 UAC 授权窗口...' 'Yellow'
    Raw '  请在弹出的窗口里点【是】。' 'Yellow'
    Log '提权中（本进程只负责拉起管理员窗口，真正的工作在管理员窗口里做）' 'Yellow'
    try { Set-Content -LiteralPath $elevFile -Value 'elevating' -Encoding UTF8 } catch {}
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $PSCommandPath))
    if ($EnableRDP) { $a += '-EnableRDP' }
    if ($Offline)   { $a += '-Offline' }
    if ($NoPause)   { $a += '-NoPause' }
    try {
        Start-Process -FilePath $psExe -ArgumentList $a -Verb RunAs -ErrorAction Stop
        Log '已拉起管理员窗口，本窗口可以关掉了。' 'Green'
    } catch {
        Log ('提权失败或被拒绝: ' + $_.Exception.Message) 'Red'
    }
    CloseLog
    exit
}

# 正式干活前先清掉上次的结束标记，避免对方误读旧结果
if ($isAdmin -or $Check) {
    try { if (Test-Path $doneFile)  { Remove-Item -LiteralPath $doneFile  -Force -ErrorAction SilentlyContinue } } catch {}
    try { if (Test-Path $elevFile) { Remove-Item -LiteralPath $elevFile -Force -ErrorAction SilentlyContinue } } catch {}
}

Head '开启 OpenSSH 服务端'
$osCaption = ''
try { $osCaption = (Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).Caption } catch {}
Raw ("  时间     : {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Raw ("  主机     : {0}" -f $HostName)
Raw ("  当前用户 : {0}" -f $UserName)
Raw ("  管理员   : {0}" -f $isAdmin)
Raw ("  系统     : {0}" -f $osCaption)
Raw ("  模式     : {0}" -f $(if ($Check) { '只体检（不改动系统）' } else { '安装/修复' }))
Raw ("  脚本     : {0}" -f $PSCommandPath)
Raw ("  日志     : {0}" -f $logFile)
Raw ''

# =====================================================================
# 2. 安装
# =====================================================================
$dstDir  = Join-Path $progFiles 'OpenSSH'
$dstSshd = Join-Path $dstDir 'sshd.exe'
$sysSshd = Join-Path $sysRoot 'System32\OpenSSH\sshd.exe'
$zip     = Join-Path $LogRoot 'OpenSSH-Win64.zip'
$folder  = Join-Path $LogRoot 'OpenSSH-Win64'

$svcExists = $false
try { $svcExists = [bool](Get-Service -Name 'sshd' -ErrorAction SilentlyContinue) } catch {}

$exePath = ''
if (Test-Path $dstSshd) { $exePath = $dstSshd }
elseif (Test-Path $sysSshd) { $exePath = $sysSshd }

function Install-FromSrc {
    param([string]$Src)
    Log ("  从本地包安装: {0}" -f $Src) 'Yellow'
    if (-not (Test-Path $dstDir)) { New-Item -ItemType Directory -Path $dstDir -Force | Out-Null }

    # 逐个复制：不用通配符，避免一个文件失败导致整批中断
    $ok = 0; $bad = 0
    foreach ($f in (Get-ChildItem -LiteralPath $Src -File -ErrorAction SilentlyContinue)) {
        try {
            Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $dstDir $f.Name) -Force -ErrorAction Stop
            $ok++
        } catch { $bad++ }
    }
    Log ("  复制文件: 成功 {0} 个, 失败 {1} 个" -f $ok, $bad) 'Gray'

    $inst = Join-Path $dstDir 'install-sshd.ps1'
    if (-not (Test-Path $inst)) {
        Log '  没找到 install-sshd.ps1，无法注册服务。' 'Red'
        return
    }

    Log '  执行 install-sshd.ps1（注册 sshd / ssh-agent 服务）...' 'Yellow'
    $oFile = Join-Path $tmpDir ('wb_sshd_install_' + $stamp + '.out')
    $eFile = $oFile + '.err'
    try {
        $p = Start-Process -FilePath $psExe `
                -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"{0}"' -f $inst)) `
                -Wait -NoNewWindow -PassThru `
                -RedirectStandardOutput $oFile -RedirectStandardError $eFile -ErrorAction Stop
        Log ("  install-sshd.ps1 退出码 = {0}" -f $p.ExitCode) 'Gray'
    } catch {
        Log ("  调用 install-sshd.ps1 失败: " + $_.Exception.Message) 'Red'
    }
    foreach ($f2 in @($oFile, $eFile)) {
        try {
            if (Test-Path $f2) {
                Get-Content -LiteralPath $f2 -ErrorAction SilentlyContinue |
                    Where-Object { "$_".Trim() } |
                    ForEach-Object { Raw ("      | " + "$_".TrimEnd()) 'DarkGray' }
            }
        } catch {}
    }
}

Head '1. OpenSSH 服务端安装情况'

$svcTxt = '未注册'; if ($svcExists) { $svcTxt = '已注册' }
$exeTxt = '(未找到)'; if ($exePath) { $exeTxt = $exePath }
Log ("sshd 服务 : {0}" -f $svcTxt)
Log ("sshd 程序 : {0}" -f $exeTxt)

$installState = 'unknown'

if ($Check) {
    $installState = 'check-only'
    Log '体检模式，跳过安装动作。' 'Yellow'
}
elseif ($svcExists -and $exePath) {
    $installState = 'already'
    Log 'OpenSSH 服务端已经装好了，跳过安装。' 'Green'
}
else {
    # ---- 找安装源：同目录已解压的文件夹 > 同目录 zip ----
    $src = ''
    if (Test-Path $folder) {
        $src = $folder
        Log '发现同目录已解压的 OpenSSH-Win64 文件夹，直接用它。' 'Green'
    }
    elseif (Test-Path $zip) {
        Log '发现同目录的 OpenSSH-Win64.zip，正在解压...' 'Green'
        $tmp = Join-Path $tmpDir ('wb_openssh_' + $stamp)
        try {
            if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue }
            Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force -ErrorAction Stop
            $sub = Get-ChildItem -LiteralPath $tmp -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($sub -and (Test-Path (Join-Path $sub.FullName 'sshd.exe'))) { $src = $sub.FullName }
            elseif (Test-Path (Join-Path $tmp 'sshd.exe')) { $src = $tmp }
        } catch { Log ("  解压失败: " + $_.Exception.Message) 'Red' }
    }
    elseif (-not $Offline) {
        Log '同目录没有本地包，尝试通过国内镜像下载（离线机器请用同目录本地包）...' 'Yellow'
        $gh = 'https://github.com/PowerShell/Win32-OpenSSH/releases/download/v9.5.0.0p1-Beta/OpenSSH-Win64.zip'
        foreach ($m in @('https://ghproxy.net/' + $gh, 'https://ghfast.top/' + $gh, $gh)) {
            try {
                Log ("  试: " + $m.Substring(0, [Math]::Min(52, $m.Length))) 'Gray'
                Invoke-WebRequest -Uri $m -OutFile $zip -TimeoutSec 600 -UseBasicParsing -ErrorAction Stop
                if ((Get-Item $zip).Length -gt 1MB) { Log '  下载成功' 'Green'; break }
                Remove-Item $zip -Force -ErrorAction SilentlyContinue
            } catch {
                Log ("  失败: " + $_.Exception.Message) 'Gray'
                if (Test-Path $zip) { Remove-Item $zip -Force -ErrorAction SilentlyContinue }
            }
        }
        if (Test-Path $zip) {
            $tmp = Join-Path $tmpDir ('wb_openssh_' + $stamp)
            try {
                Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force -ErrorAction Stop
                $sub = Get-ChildItem -LiteralPath $tmp -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
                if ($sub) { $src = $sub.FullName }
            } catch {}
        }
    }
    else {
        Log '离线模式：不联网。' 'Yellow'
    }

    # ---- 安装 ----
    if ($src) {
        Install-FromSrc $src
        # 重新检测
        try { $svcExists = [bool](Get-Service -Name 'sshd' -ErrorAction SilentlyContinue) } catch {}
        if (Test-Path $dstSshd) { $exePath = $dstSshd }
        elseif (Test-Path $sysSshd) { $exePath = $sysSshd }
        if ($svcExists) { $installState = 'installed'; Log '安装成功：sshd 服务已注册。' 'Green' }
        else { $installState = 'failed'; Log '安装失败：sshd 服务仍未注册。' 'Red' }
    } else {
        $installState = 'no-source'
        Log '没找到可用的安装源（同目录既没有 OpenSSH-Win64 文件夹，也没有 .zip）。' 'Red'
        Log '解决办法：把 OpenSSH-Win64.zip 放到本脚本同一个文件夹里，再运行一次。' 'Yellow'
        Log '下载地址: https://github.com/PowerShell/Win32-OpenSSH/releases' 'Yellow'
    }
}

# 说明：不再往 C:\Windows\System32\OpenSSH 复制文件。
# 那个目录归 TrustedInstaller 所有，管理员也写不进去，
# 而且完全没必要 —— 服务用的是 C:\Program Files\OpenSSH\sshd.exe。
if (-not $Check) {
    Log '（已跳过 System32\OpenSSH 副本：该目录受系统保护且非必需）' 'DarkGray'
    # 确保 Program Files\OpenSSH 在机器 PATH 里，方便 scp/sftp
    try {
        $mp = [Environment]::GetEnvironmentVariable('Path', 'Machine')
        if ($mp -and ($mp -notlike ('*' + $dstDir + '*'))) {
            [Environment]::SetEnvironmentVariable('Path', ($mp.TrimEnd(';') + ';' + $dstDir), 'Machine')
            Log '已把 C:\Program Files\OpenSSH 加进系统 PATH。' 'Gray'
        }
    } catch {}
}

# =====================================================================
# 3. 服务
# =====================================================================
Head '2. 服务 sshd / ssh-agent'

$sshdRunning = 'Unknown'
if (-not $Check) {
    foreach ($svc in @('sshd', 'ssh-agent')) {
        $s = $null
        try { $s = Get-Service -Name $svc -ErrorAction SilentlyContinue } catch {}
        if (-not $s) { Log ("{0}: 服务不存在（安装没成功）" -f $svc) 'Red'; continue }
        try { Set-Service -Name $svc -StartupType Automatic -ErrorAction Stop }
        catch { Log ("{0}: 设置开机自启失败 - {1}" -f $svc, $_.Exception.Message) 'Yellow' }
        try {
            if ($s.Status -ne 'Running') { Start-Service -Name $svc -ErrorAction Stop }
            $now = (Get-Service -Name $svc).Status
            Log ("{0}: {1}，开机自启" -f $svc, $now) 'Green'
        } catch {
            Log ("{0}: 启动失败 - {1}" -f $svc, $_.Exception.Message) 'Red'
        }
    }
}

$svcObj = $null
try { $svcObj = Get-Service -Name 'sshd' -ErrorAction SilentlyContinue } catch {}
if ($svcObj) { $sshdRunning = [string]$svcObj.Status }
$startType = ''
try { if ($svcObj) { $startType = [string]$svcObj.StartType } } catch {}
Log ("sshd 当前状态: {0} / 启动类型 {1}" -f $sshdRunning, $startType)

# =====================================================================
# 4. 防火墙
# =====================================================================
Head '3. 防火墙放行 22 端口'

$fwOk = 'no'
if (-not $Check) {
    try {
        Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue |
            Remove-NetFirewallRule -ErrorAction SilentlyContinue
        New-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -DisplayName 'OpenSSH Server (sshd)' `
            -Enabled True -Direction Inbound -Protocol TCP -Action Allow -LocalPort 22 `
            -RemoteAddress LocalSubnet -Profile Any -ErrorAction Stop | Out-Null
        $fwOk = 'yes'
        Log '已放行 TCP 22（仅本地子网）' 'Green'
    } catch {
        Log ("New-NetFirewallRule 失败: " + $_.Exception.Message) 'Yellow'
        Log '改用 netsh 兜底...' 'Yellow'
        try {
            $r = & netsh advfirewall firewall add rule name="OpenSSH-Server-In-TCP" dir=in action=allow protocol=TCP localport=22 remoteip=localsubnet 2>&1
            Log ("  netsh: " + ($r -join ' ')) 'Gray'
            $fwOk = 'netsh'
        } catch { Log ("netsh 也失败: " + $_.Exception.Message) 'Red' }
    }
} else {
    try {
        $rule = Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue
        if ($rule) { $fwOk = 'exists'; Log '防火墙规则 OpenSSH-Server-In-TCP 已存在。' 'Green' }
        else { Log '防火墙规则 OpenSSH-Server-In-TCP 不存在。' 'Yellow' }
    } catch {}
}

# =====================================================================
# 5. 免密登录公钥
# =====================================================================
Head '4. 免密登录公钥'

$PUBKEY = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIK6P15GUxuiG6dk+g9dsIo3qjSTzynrzyMSFocHtOPSa workbuddy-ai-remote'
$admKey = Join-Path $progData 'ssh\administrators_authorized_keys'
$keyOk  = 'no'
$keyFiles = @()

function Add-PubKey {
    param([string]$File, [string]$GrantUser)
    $dir = Split-Path -Parent $File
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $lines = @()
    if (Test-Path $File) { $lines = @(Get-Content -LiteralPath $File -ErrorAction SilentlyContinue) }
    if ($lines -notcontains $PUBKEY) {
        Add-Content -LiteralPath $File -Value $PUBKEY -Encoding ascii
    }
    if ($GrantUser) {
        & icacls $File /inheritance:r /grant ($GrantUser + ':F') /grant 'SYSTEM:F' /grant 'Administrators:F' 2>&1 | Out-Null
    } else {
        & icacls $File /inheritance:r /grant 'Administrators:F' /grant 'SYSTEM:F' 2>&1 | Out-Null
    }
}

if (-not $Check) {
    # 4a. 管理员统一密钥文件（管理员账户走这条）
    try {
        Add-PubKey -File $admKey
        $keyOk = 'yes'
        $keyFiles += $admKey
        Log ("已写入: {0}" -f $admKey) 'Green'
    } catch {
        Log ("写 administrators_authorized_keys 失败: " + $_.Exception.Message) 'Red'
    }

    # 4b. 每个用户自己的 .ssh\authorized_keys（非管理员账户走这条）
    $admins = @()
    try {
        $admins = @(Get-LocalGroupMember -Group 'Administrators' -ErrorAction Stop |
            Where-Object { $_.ObjectClass -eq 'User' } |
            ForEach-Object { ($_.Name -split '\\')[-1] } |
            Where-Object { $_ -and ($_ -notmatch '^S-1-') })
    } catch {}
    if (-not $admins.Count) {
        try {
            $started = $false
            foreach ($ln in @(net localgroup Administrators 2>&1 | ForEach-Object { "$_" })) {
                if ($ln -match '^-{3,}') { $started = $true; continue }
                if ($started) {
                    if ($ln -match '命令成功完成|command completed') { break }
                    $t = $ln.Trim()
                    if ($t -and ($t -notmatch '^S-1-')) { $admins += $t }
                }
            }
        } catch {}
    }
    if ($UserName -and ($admins -notcontains $UserName)) { $admins += $UserName }
    $admins = @($admins | Select-Object -Unique)
    Log ("管理员账户: {0}" -f ($admins -join ', '))

    $profMap = @{}
    try {
        Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList' -ErrorAction SilentlyContinue |
            ForEach-Object {
                $p = Get-ItemProperty -LiteralPath $_.PSPath -ErrorAction SilentlyContinue
                if ($p.ProfileImagePath) { $profMap[(Split-Path -Leaf $p.ProfileImagePath)] = $p.ProfileImagePath }
            }
    } catch {}

    foreach ($u in $admins) {
        try {
            $prof = $profMap[$u]
            if (-not $prof -or -not (Test-Path $prof)) { continue }
            $f = Join-Path (Join-Path $prof '.ssh') 'authorized_keys'
            Add-PubKey -File $f -GrantUser $u
            $keyFiles += $f
            Log ("已写入: {0}" -f $f) 'Green'
        } catch {
            Log ("为 {0} 写公钥失败: {1}" -f $u, $_.Exception.Message) 'Yellow'
        }
    }
}

# =====================================================================
# 6. 默认 Shell（可选，方便远端执行命令）
# =====================================================================
Head '5. 默认 Shell'
$psShell = Join-Path $sysRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
if (-not $Check) {
    try {
        if (-not (Test-Path 'HKLM:\SOFTWARE\OpenSSH')) { New-Item -Path 'HKLM:\SOFTWARE\OpenSSH' -Force | Out-Null }
        New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name 'DefaultShell' -Value $psShell -PropertyType String -Force | Out-Null
        Log ("DefaultShell -> {0}" -f $psShell) 'Green'
    } catch {
        Log ("设置 DefaultShell 失败（不影响 SSH 登录）: " + $_.Exception.Message) 'Yellow'
    }
}

# =====================================================================
# 7. 可选：远程桌面
# =====================================================================
if ($EnableRDP -and (-not $Check)) {
    Head '6. 开启远程桌面'
    try {
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server' -Name 'fDenyTSConnections' -Value 0 -Type DWord -Force
        Enable-NetFirewallRule -DisplayGroup '远程桌面' -ErrorAction SilentlyContinue
        Enable-NetFirewallRule -DisplayGroup 'Remote Desktop' -ErrorAction SilentlyContinue
        Log '远程桌面已开启（3389）' 'Green'
    } catch { Log ("开启远程桌面失败: " + $_.Exception.Message) 'Red' }
}

# =====================================================================
# 8. 自检
# =====================================================================
Head '7. 自检'

$ips = @()
try {
    $ips = @(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.)' } |
        Select-Object -ExpandProperty IPAddress)
} catch {}

$port22 = $false
try {
    $c = @(Get-NetTCPConnection -LocalPort 22 -State Listen -ErrorAction SilentlyContinue)
    if ($c.Count -gt 0) { $port22 = $true }
} catch {}
if (-not $port22) {
    try {
        $l = @(netstat -ano 2>$null | Select-String ':22\s' | Select-String 'LISTENING')
        if ($l.Count -gt 0) { $port22 = $true }
    } catch {}
}

$adminsTxt = '(未知)'
try {
    $a2 = @(Get-LocalGroupMember -Group 'Administrators' -ErrorAction SilentlyContinue |
        Where-Object { $_.ObjectClass -eq 'User' } |
        ForEach-Object { ($_.Name -split '\\')[-1] } |
        Where-Object { $_ -and ($_ -notmatch '^S-1-') })
    if ($a2.Count) { $adminsTxt = ($a2 -join ',') }
} catch {}
if ($adminsTxt -eq '(未知)') {
    try {
        $tmpAdmins = @()
        $started2 = $false
        foreach ($ln in @(net localgroup Administrators 2>&1 | ForEach-Object { "$_" })) {
            if ($ln -match '^-{3,}') { $started2 = $true; continue }
            if ($started2) {
                if ($ln -match '命令成功完成|command completed') { break }
                $t = $ln.Trim()
                if ($t -and ($t -notmatch '^S-1-')) { $tmpAdmins += $t }
            }
        }
        if ($tmpAdmins.Count) { $adminsTxt = ($tmpAdmins -join ',') }
    } catch {}
}

# 主 IP：走默认路由的那个网卡（排除 VMware / Hyper-V / WSL 的虚拟网卡）
$primaryIp = ''
try {
    $def = Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
        Sort-Object RouteMetric | Select-Object -First 1
    if ($def) {
        $primaryIp = [string](Get-NetIPAddress -InterfaceIndex $def.InterfaceIndex `
            -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Select-Object -First 1 -ExpandProperty IPAddress)
    }
} catch {}
if (-not $primaryIp -and $ips.Count -gt 0) { $primaryIp = $ips[0] }

if ($sshdRunning -eq 'Running') { Log 'sshd 正在运行  OK' 'Green' }
else { Log ("sshd 状态异常: {0}" -f $sshdRunning) 'Red' }
if ($port22) { Log '22 端口正在监听  OK' 'Green' }
else { Log '22 端口没有监听' 'Red' }

# 安装后重新刷新这两个描述，避免汇总里还是"未注册"
$svcTxt = '未注册'; if (Get-Service -Name 'sshd' -ErrorAction SilentlyContinue) { $svcTxt = '已注册' }
$exeTxt = '(未找到)'
if (Test-Path $dstSshd) { $exeTxt = $dstSshd }
elseif (Test-Path $sysSshd) { $exeTxt = $sysSshd }

# =====================================================================
# 9. 结果汇总（远端程序自动解析这一段）
# =====================================================================
Head '结果汇总'
Raw '----- WB-RESULT-BEGIN -----' 'Cyan'
Raw ("COMPUTERNAME={0}" -f $HostName)
Raw ("USERNAME={0}" -f $UserName)
Raw ("OS={0}" -f $osCaption)
Raw ("IP={0}" -f ($ips -join ','))
Raw ("IP_PRIMARY={0}" -f $primaryIp)
Raw ("ADMINS={0}" -f $adminsTxt)
Raw ("INSTALL={0}" -f $installState)
Raw ("SSHD_SERVICE={0}" -f $svcTxt)
Raw ("SSHD_EXE={0}" -f $exeTxt)
Raw ("SSHD_STATUS={0}" -f $sshdRunning)
Raw ("PORT22_LISTENING={0}" -f $port22)
Raw ("FIREWALL={0}" -f $fwOk)
Raw ("PUBKEY={0}" -f $keyOk)
Raw ("PUBKEY_FILES={0}" -f ($keyFiles -join ';'))
Raw ("CHECK_MODE={0}" -f $Check)
Raw '----- WB-RESULT-END -----' 'Cyan'

Raw ''
if ($port22 -and $sshdRunning -eq 'Running') {
    Raw '  一切就绪：远端现在可以用下面这条命令连进来' 'Green'
    Raw ("      ssh -i id_wb {0}@{1}" -f ($adminsTxt -split ',')[0], $primaryIp) 'Green'
} else {
    Raw '  还没就绪，请看上面标红的那几行。' 'Yellow'
}

$code = 1
if ($port22 -and $sshdRunning -eq 'Running') { $code = 0 }

Raw ''
Raw ("  本次日志: {0}" -f $logFile) 'Cyan'
Raw ("  对方读取: {0}" -f $logLatest) 'Cyan'

CloseLog
MarkDone $code

if ((-not $Check) -and (-not $NoPause)) { try { Read-Host '按回车关闭窗口' | Out-Null } catch {} }
exit $code
