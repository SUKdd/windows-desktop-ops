<#
=====================================================================
  局域网共享 一键修复  (Windows 10 / 11 通用)
=====================================================================
  用法 —— 必须【以管理员身份】运行：

    .\fix_share.ps1                    默认：建专用账户 smbuser，开放全部自定义共享(读写)
    .\fix_share.ps1 -ReadOnly          共享权限只给"读取"，不给写
    .\fix_share.ps1 -Mode Guest        改用 Guest 来宾（无密码，安全性低，24H2 上可能仍失败）
    .\fix_share.ps1 -User abc -Pass 12345678   自定义账户名与密码

  它做了什么：
    1. 建立/确认一个带密码的专用共享账户（或启用 Guest）
    2. 给所有自定义共享授予该账户权限
    3. 补 NTFS 权限
    4. 把"网络发现"相关服务设为自动并启动
    5. 打开防火墙的"文件和打印机共享"规则 + 445 端口
    6. 放宽 SMB 签名/加密要求（兼容手机、老设备）
    7. 重启共享服务

  可回滚：脚本会把每一步写进桌面日志；账户可用 net user <名> /delete 删除。
=====================================================================
#>

[CmdletBinding()]
param(
    [ValidateSet('Account', 'Guest')][string]$Mode = 'Account',
    [string]$User = 'CMCC',
    [string]$Pass = '<手机号>',
    [switch]$ReadOnly
)

$ErrorActionPreference = 'Continue'

# ---------- 控制台编码 ----------
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

# ---------- 自提权 ----------
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host '需要管理员权限，正在申请提权...' -ForegroundColor Yellow
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`"", '-Mode', $Mode, '-User', $User, '-Pass', $Pass)
    if ($ReadOnly) { $a += '-ReadOnly' }
    Start-Process -FilePath 'powershell.exe' -ArgumentList $a -Verb RunAs
    exit
}

$stamp   = Get-Date -Format 'yyyyMMdd_HHmmss'
$desktop = [Environment]::GetFolderPath('Desktop')
$logTxt  = Join-Path $desktop "共享修复日志_$stamp.txt"
$script:LogLines = New-Object System.Collections.Generic.List[string]

function Log {
    param([string]$Msg, [string]$Color = 'Gray')
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Msg
    $script:LogLines.Add($line) | Out-Null
    Write-Host $line -ForegroundColor $Color
}
function Head { param([string]$M) Write-Host ''; Write-Host ('=' * 62) -ForegroundColor Cyan; Write-Host "  $M" -ForegroundColor Cyan; Write-Host ('=' * 62) -ForegroundColor Cyan }

Head '局域网共享一键修复'
Log ("主机: {0}   系统: {1}" -f $env:COMPUTERNAME, (Get-CimInstance Win32_OperatingSystem).Caption) 'White'
Log ("模式: {0}   共享权限: {1}" -f $Mode, $(if ($ReadOnly) { '只读' } else { '读写' })) 'White'

# =====================================================================
# 1. 账户
# =====================================================================
Head '1. 账户准备'

if ($Mode -eq 'Account') {
    $acct = "$env:COMPUTERNAME\$User"
    $exists = $null -ne (Get-LocalUser -Name $User -ErrorAction SilentlyContinue)
    if (-not $exists) {
        try {
            $sec = ConvertTo-SecureString $Pass -AsPlainText -Force
            New-LocalUser -Name $User -Password $sec -FullName 'SMB 共享账户' -Description '局域网共享专用' -PasswordNeverExpires -ErrorAction Stop | Out-Null
            Log "已创建本地账户: $User" 'Green'
        } catch {
            Log "创建账户失败: $($_.Exception.Message)" 'Red'
        }
    } else {
        try {
            $sec = ConvertTo-SecureString $Pass -AsPlainText -Force
            Set-LocalUser -Name $User -Password $sec -PasswordNeverExpires $true -ErrorAction Stop
            Log "账户 $User 已存在，已重置密码" 'Yellow'
        } catch { Log "重置密码失败: $($_.Exception.Message)" 'Red' }
    }
    # 只加入 Users 组（不给管理员）
    try {
        Add-LocalGroupMember -Group 'Users' -Member $User -ErrorAction SilentlyContinue
        Log "$User 已加入 Users 组（非管理员）" 'Gray'
    } catch {}
    Log "访问凭据 ->  用户名: $acct    密码: $Pass" 'Cyan'
}
else {
    Log 'Guest 模式：启用来宾账户并放开空密码网络登录' 'Yellow'
    try { net user guest /active:yes | Out-Null; Log 'Guest 已启用' 'Gray' } catch { Log "启用 Guest 失败: $($_.Exception.Message)" 'Red' }
    try { net user guest /passwordreq:no | Out-Null } catch {}
    try {
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -Name 'LimitBlankPasswordUse' -Value 0 -Type DWord -Force
        Log 'LimitBlankPasswordUse = 0 （允许空密码网络登录）' 'Gray'
    } catch { Log "写 LimitBlankPasswordUse 失败: $($_.Exception.Message)" 'Red' }
    try {
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -Name 'restrictanonymous' -Value 0 -Type DWord -Force
        Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa' -Name 'everyoneincludesanonymous' -Value 1 -Type DWord -Force
        Log '已允许匿名枚举共享' 'Gray'
    } catch {}
    $acct = "$env:COMPUTERNAME\Guest"
    Log '访问凭据 ->  用户名: Guest    密码: (空)' 'Cyan'
}

# =====================================================================
# 2. 共享权限
# =====================================================================
Head '2. 给共享授权'

$shares = @()
try {
    $shares = Get-SmbShare | Where-Object { $_.Name -notlike '*$' -and $_.Name -ne 'IPC$' }
} catch {
    Log "枚举共享失败: $($_.Exception.Message)" 'Red'
}

if ($shares.Count -eq 0) {
    Log '本机没有自定义共享。请先右键文件夹 -> 属性 -> 共享 -> 高级共享。' 'Yellow'
}
else {
    $right = if ($ReadOnly) { 'Read' } else { 'Change' }
    foreach ($s in $shares) {
        $path = $s.Path
        $sensitive = $false
        if ($path -match '^[A-Za-z]:\\Users' -or $path -match '^[A-Za-z]:\\$' -or $path -match '^[A-Za-z]:\\Windows') { $sensitive = $true }

        Write-Host ''
        Write-Host ("  >> {0}   ({1}){2}" -f $s.Name, $path, $(if ($sensitive) { '   [敏感路径!]' } else { '' })) -ForegroundColor $(if ($sensitive) { 'Yellow' } else { 'White' })

        # 共享权限
        try {
            Grant-SmbShareAccess -Name $s.Name -AccountName $acct -AccessRight $right -Force -ErrorAction Stop | Out-Null
            Log ("  共享权限: 已授予 {0} -> {1}" -f $acct, $right) 'Green'
        } catch { Log ("  共享权限授予失败: {0}" -f $_.Exception.Message) 'Red' }

        # NTFS 权限
        if ($path -and (Test-Path -LiteralPath $path)) {
            try {
                $perm = if ($ReadOnly) { '(OI)(CI)(RX)' } else { '(OI)(CI)(M)' }
                & icacls.exe "$path" /grant "${acct}:$perm" /C /Q 2>&1 | Out-Null
                Log ("  NTFS 权限: 已授予 {0} -> {1}" -f $acct, $perm) 'Green'
            } catch { Log ("  NTFS 授权失败: {0}" -f $_.Exception.Message) 'Red' }
        }
    }
}

# =====================================================================
# 3. 网络发现服务
# =====================================================================
Head '3. 网络发现服务'
foreach ($svc in 'fdPHost', 'FDResPub', 'SSDPSRV', 'upnphost', 'lmhosts', 'LanmanServer', 'LanmanWorkstation') {
    try {
        Set-Service -Name $svc -StartupType Automatic -ErrorAction Stop
        Start-Service -Name $svc -ErrorAction SilentlyContinue
        Log "$svc -> 自动启动" 'Gray'
    } catch { Log "$svc 设置失败: $($_.Exception.Message)" 'Red' }
}

# =====================================================================
# 4. 防火墙
# =====================================================================
Head '4. 防火墙放行'
try {
    $rules = Get-NetFirewallRule -Direction Inbound -ErrorAction Stop | Where-Object {
        $_.DisplayGroup -like '*文件和打印机共享*' -or $_.DisplayGroup -like '*File and Printer Sharing*'
    }
    if ($rules) {
        $rules | Enable-NetFirewallRule -ErrorAction SilentlyContinue
        Log ("已启用 {0} 条 文件和打印机共享 入站规则" -f $rules.Count) 'Green'
    } else { Log '未找到内置共享规则' 'Yellow' }
} catch { Log "启用防火墙规则失败: $($_.Exception.Message)" 'Red' }

# 兜底：显式放行 445（仅限本地子网）
try {
    if (-not (Get-NetFirewallRule -DisplayName 'LAN-SMB-445-Allow' -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName 'LAN-SMB-445-Allow' -Direction Inbound -Protocol TCP `
            -LocalPort 445 -RemoteAddress LocalSubnet -Action Allow -Profile Any -ErrorAction Stop | Out-Null
        Log '已新增规则: LAN-SMB-445-Allow (仅本地子网)' 'Green'
    } else { Log '规则 LAN-SMB-445-Allow 已存在' 'Gray' }
} catch { Log "新增 445 规则失败: $($_.Exception.Message)" 'Red' }

# =====================================================================
# 5. SMB 兼容性（兼容手机 / 老设备）
# =====================================================================
Head '5. SMB 签名 / 加密 放宽'
$LW = 'HKLM:\SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters'
$LS = 'HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters'
try {
    Set-ItemProperty $LW -Name 'RequireSecuritySignature' -Value 0 -Type DWord -Force
    Set-ItemProperty $LW -Name 'EnableSecuritySignature'  -Value 1 -Type DWord -Force
    Log '客户端: 不强制签名（兼容手机/老设备）' 'Gray'
} catch { Log "客户端签名设置失败: $($_.Exception.Message)" 'Red' }
try {
    Set-ItemProperty $LS -Name 'RequireSecuritySignature' -Value 0 -Type DWord -Force
    Set-ItemProperty $LS -Name 'EnableSecuritySignature'  -Value 0 -Type DWord -Force
    Log '服务端: 不强制签名' 'Gray'
} catch { Log "服务端签名设置失败: $($_.Exception.Message)" 'Red' }
try {
    Set-SmbServerConfiguration -EncryptData $false -Force -ErrorAction Stop
    Log '服务端: 不强制加密' 'Gray'
} catch { Log "关闭强制加密失败(可忽略): $($_.Exception.Message)" 'Yellow' }

# 允许不安全的来宾登录（Guest 模式下尤其需要）
try {
    if (-not (Test-Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation')) {
        New-Item 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation' -Force | Out-Null
    }
    Set-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation' -Name 'AllowInsecureGuestAuth' -Value 1 -Type DWord -Force
    Log '已启用"允许不安全的来宾登录"' 'Gray'
} catch { Log "AllowInsecureGuestAuth 设置失败: $($_.Exception.Message)" 'Red' }

# =====================================================================
# 6. 重启服务
# =====================================================================
Head '6. 重启共享服务'
try { Restart-Service LanmanServer -Force -ErrorAction Stop; Log 'LanmanServer 已重启' 'Green' }
catch { Log "重启 LanmanServer 失败: $($_.Exception.Message)" 'Red' }

# =====================================================================
# 汇总
# =====================================================================
Head '完成 —— 请把下面这段发回去'
$ips = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -notmatch '^(127\.|169\.254\.|192\.168\.(160|24)\.)' -and $_.PrefixOrigin -ne 'WellKnown' } |
        Select-Object -ExpandProperty IPAddress) -join ', '

Write-Host ''
Write-Host ("  计算机名 : {0}" -f $env:COMPUTERNAME) -ForegroundColor White
Write-Host ("  本机 IP  : {0}" -f $ips) -ForegroundColor White
Write-Host ("  登录账号 : {0}" -f $acct) -ForegroundColor Cyan
Write-Host ("  登录密码 : {0}" -f $(if ($Mode -eq 'Account') { $Pass } else { '(空)' })) -ForegroundColor Cyan
Write-Host ''
Write-Host '  共享列表：' -ForegroundColor White
foreach ($s in $shares) { Write-Host ("    {0}  ->  {1}" -f $s.Name, $s.Path) -ForegroundColor Gray }
Write-Host ''
Write-Host '  手机上填：' -ForegroundColor Yellow
Write-Host '    服务器/主机 : 上面那个 IP' -ForegroundColor Yellow
Write-Host '    用户名      : 上面那个账号' -ForegroundColor Yellow
Write-Host '    密码        : 上面那个密码' -ForegroundColor Yellow
Write-Host ''
Write-Host '  ⚠ 改完请【重启一次】这台电脑，效果最稳。' -ForegroundColor Yellow
Write-Host ''

try {
    $script:LogLines | Out-File -FilePath $logTxt -Encoding UTF8
    Write-Host ("  日志：{0}" -f $logTxt) -ForegroundColor Green
} catch {}

Read-Host '按回车退出'
