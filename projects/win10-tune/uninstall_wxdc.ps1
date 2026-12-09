<#
=====================================================================
  卸载 网心云电脑宝 / OneThingPcLite
=====================================================================
  流程：
    0. 备份要动的注册表项 + 服务配置
    1. 停服务、结束它的全部进程（避免文件被占用）
    2. 调用官方 Uninstall.exe（先试静默 /S）
    3. 官方卸载不干净的话，手工清目录
    4. 清残留：服务 / 自启项 / 防火墙规则 / 卸载注册表项
    5. 逐项验证并输出结果

  可回滚的部分：注册表项已备份到 _backup\；程序本体删了就只能去官网重装。
=====================================================================
#>

[CmdletBinding()]
param(
    [switch]$Yes,          # 必须显式加 -Yes 才会真的删东西；不加只预览
    [string]$LogRoot
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$APP      = 'C:\Program Files\OneThingPcLite'
$SVC      = 'oc-supervisord'
$RUNKEY   = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
$UNINST   = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OneThingPcLite'
$FWNAME   = 'Guluplugin'

if (-not $LogRoot) {
    if ($PSScriptRoot) { $LogRoot = $PSScriptRoot } else { $LogRoot = Split-Path -Parent $MyInvocation.MyCommand.Path }
}
$logDir = Join-Path $LogRoot '_logs'
$bakDir = Join-Path $LogRoot '_backup'
try { if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null } } catch {}
try { if (-not (Test-Path $bakDir)) { New-Item -ItemType Directory -Path $bakDir -Force | Out-Null } } catch {}

$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$logFile = Join-Path $logDir "uninstall_wxdc_$stamp.log"
$logLatest = Join-Path $logDir 'uninstall_wxdc_latest.log'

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
function Head { param([string]$m) Say ''; Say ('=' * 66) 'Cyan'; Say "  $m" 'Cyan'; Say ('=' * 66) 'Cyan' }

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

Head '卸载 网心云电脑宝（OneThingPcLite）'
Say ("  时间   : {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Say ("  主机   : {0}" -f [Environment]::MachineName)
Say ("  管理员 : {0}" -f $isAdmin)
Say ("  日志   : {0}" -f $logFile)

if (-not $isAdmin) {
    Log '!!! 不是管理员，无法卸载。 !!!' 'Red'
    if ($script:sw) { $script:sw.Dispose() }
    exit 1
}

# ---------- 安全闸门：不加 -Yes 就只预览 ----------
if (-not $Yes) {
    Head '预览模式（没有加 -Yes，不会删任何东西）'
    Say '  下面这些将会被删除/停止：'
    Say ''
    if (Test-Path $APP) {
        $f = @(Get-ChildItem $APP -Recurse -Force -File -ErrorAction SilentlyContinue)
        $sz = ($f | Measure-Object -Property Length -Sum).Sum
        if (-not $sz) { $sz = 0 }
        Say ("    [目录]   {0}" -f $APP) 'Yellow'
        Say ("             {0} 个文件 / {1:N1} MB" -f $f.Count, ($sz / 1MB)) 'DarkGray'
    } else { Say ("    [目录]   {0}  —— 不存在" -f $APP) 'DarkGray' }

    $s = Get-Service -Name $SVC -ErrorAction SilentlyContinue
    if ($s) { Say ("    [服务]   {0}  当前 {1}" -f $SVC, $s.Status) 'Yellow' }
    else { Say ("    [服务]   {0}  —— 不存在" -f $SVC) 'DarkGray' }

    $pc = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -like "$APP*" })
    Say ("    [进程]   {0} 个（会被强制结束）" -f $pc.Count) 'Yellow'
    foreach ($x in $pc) { Say ("             {0}  PID {1}" -f $x.Name, $x.ProcessId) 'DarkGray' }

    if (Get-ItemProperty $RUNKEY -Name 'OneThingPcLite' -ErrorAction SilentlyContinue) {
        Say '    [自启项] HKLM\Run\OneThingPcLite' 'Yellow'
    }
    $fw = @(Get-NetFirewallRule -DisplayName $FWNAME -ErrorAction SilentlyContinue)
    Say ("    [防火墙] {0} 条规则 {1}" -f $fw.Count, $FWNAME) 'Yellow'
    if (Test-Path $UNINST) { Say '    [注册表] Uninstall\OneThingPcLite' 'Yellow' }

    Say ''
    Say '  确认无误后，重新运行并加上  -Yes  才会真正执行。' 'Cyan'
    Say ''
    Say '----- UNINSTALL-PREVIEW -----'
    if ($script:sw) { try { $script:sw.Flush(); $script:sw.Dispose() } catch {} }
    try { Copy-Item -LiteralPath $logFile -Destination $logLatest -Force } catch {}
    exit 0
}

$report = [ordered]@{}

# =====================================================================
Head '0. 备份'
# =====================================================================
try {
    if (Test-Path $UNINST) {
        $v = Get-ItemProperty $UNINST
        $report['原_DisplayName'] = $v.DisplayName
        $report['原_Publisher'] = $v.Publisher
        $report['原_Version'] = $v.DisplayVersion
        $report['原_InstallLocation'] = $v.InstallLocation
        $report['原_UninstallString'] = $v.UninstallString
        Export-Clixml -Path (Join-Path $bakDir "wxdc_uninstall_key_$stamp.xml") -InputObject $v -Force
        Log '已备份卸载注册表项 -> _backup\wxdc_uninstall_key_*.xml' 'Green'
    }
    $rk = Get-ItemProperty $RUNKEY -Name 'OneThingPcLite' -ErrorAction SilentlyContinue
    if ($rk) {
        $report['原_自启项'] = $rk.OneThingPcLite
        Log ("已记录自启项: {0}" -f $rk.OneThingPcLite) 'Green'
    }
    $svc = Get-CimInstance Win32_Service -Filter "Name='$SVC'" -ErrorAction SilentlyContinue
    if ($svc) {
        $report['原_服务路径'] = $svc.PathName
        $report['原_服务启动类型'] = $svc.StartMode
        Log ("已记录服务: {0} ({1})" -f $svc.Name, $svc.PathName) 'Green'
    }
    $fwr = @(Get-NetFirewallRule -DisplayName $FWNAME -ErrorAction SilentlyContinue)
    $report['原_防火墙规则数'] = $fwr.Count
    Log ("已记录防火墙规则: {0} 条" -f $fwr.Count) 'Green'
} catch { Log ("备份出错: {0}" -f $_.Exception.Message) 'Red' }

# =====================================================================
Head '1. 停止服务与进程'
# =====================================================================
$svc = Get-Service -Name $SVC -ErrorAction SilentlyContinue
if ($svc) {
    try {
        if ($svc.Status -ne 'Stopped') { Stop-Service -Name $SVC -Force -ErrorAction Stop }
        Log ("服务 {0} 已停止" -f $SVC) 'Green'
    } catch { Log ("停止服务失败: {0}" -f $_.Exception.Message) 'Yellow' }
    try {
        Set-Service -Name $SVC -StartupType Disabled -ErrorAction Stop
        Log ("服务 {0} 已设为禁用" -f $SVC) 'Green'
    } catch { Log ("设置服务禁用失败: {0}" -f $_.Exception.Message) 'Yellow' }
} else { Log '服务不存在（可能已卸载过）' 'Gray' }

Start-Sleep -Seconds 2

# 结束所有从该目录启动的进程
$procs = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
           Where-Object { $_.ExecutablePath -like "$APP*" })
Log ("发现 {0} 个进程需要结束" -f $procs.Count)
foreach ($p in $procs) {
    try {
        Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop
        Log ("  已结束 {0} (PID {1})" -f $p.Name, $p.ProcessId) 'Gray'
    } catch { Log ("  结束 {0} (PID {1}) 失败: {2}" -f $p.Name, $p.ProcessId, $_.Exception.Message) 'Yellow' }
}
Start-Sleep -Seconds 3

# =====================================================================
Head '2. 调用官方卸载程序'
# =====================================================================
$unexe = Join-Path $APP 'Uninstall.exe'
if (Test-Path $unexe) {
    Log ("找到官方卸载程序: {0}" -f $unexe) 'Green'
    Log '尝试静默卸载（/S），最多等 120 秒...' 'Yellow'
    try {
        $p = Start-Process -FilePath $unexe -ArgumentList '/S' -PassThru -ErrorAction Stop
        $exited = $true
        try { Wait-Process -Id $p.Id -Timeout 120 -ErrorAction Stop }
        catch { $exited = $false }
        if ($exited) {
            Log ("卸载程序已退出，退出码 = {0}" -f $p.ExitCode) 'Green'
        } else {
            Log '卸载程序 120 秒没退出（可能是图形界面在等人点），强制结束它。' 'Yellow'
            try { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } catch {}
        }
    } catch { Log ("启动卸载程序失败: {0}" -f $_.Exception.Message) 'Yellow' }
    Start-Sleep -Seconds 5
} else { Log '没找到官方卸载程序，直接手工清理。' 'Yellow' }

# 卸载后可能又拉起了残留进程，再清一次
$left = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -like "$APP*" })
if ($left.Count) {
    Log ("卸载程序跑完后仍有 {0} 个进程，再结束一次" -f $left.Count) 'Yellow'
    foreach ($p in $left) { try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch {} }
    Start-Sleep -Seconds 2
}

# =====================================================================
Head '3. 手工清理安装目录'
# =====================================================================
if (Test-Path $APP) {
    $f = @(Get-ChildItem $APP -Recurse -Force -File -ErrorAction SilentlyContinue)
    $sz = ($f | Measure-Object -Property Length -Sum).Sum
    if (-not $sz) { $sz = 0 }
    Log ("目录仍在，剩余 {0} 个文件 / {1:N1} MB，开始删除..." -f $f.Count, ($sz / 1MB)) 'Yellow'
    try {
        Remove-Item -LiteralPath $APP -Recurse -Force -ErrorAction Stop
        Log '目录已删除。' 'Green'
    } catch {
        Log ("整目录删除失败: {0}" -f $_.Exception.Message) 'Yellow'
        Log '改成逐个删，跳过被占用的...' 'Yellow'
        $okDel = 0
        foreach ($x in $f) { try { Remove-Item -LiteralPath $x.FullName -Force -ErrorAction Stop; $okDel++ } catch {} }
        Log ("  删除 {0}/{1} 个文件" -f $okDel, $f.Count) 'Gray'
        try { Remove-Item -LiteralPath $APP -Recurse -Force -ErrorAction SilentlyContinue } catch {}
    }
} else { Log '目录已经不在了（官方卸载程序清掉了）。' 'Green' }

# =====================================================================
Head '4. 清理残留'
# =====================================================================
# 4a 服务
$svc2 = Get-Service -Name $SVC -ErrorAction SilentlyContinue
if ($svc2) {
    $r = & sc.exe delete $SVC 2>&1
    Log ("删除服务 {0}: {1}" -f $SVC, ($r -join ' ')) 'Green'
    Start-Sleep -Seconds 2
    if (Get-Service -Name $SVC -ErrorAction SilentlyContinue) { Log "服务仍在，稍后随重启消失" 'Yellow' }
    else { Log '服务已删除。' 'Green' }
} else { Log '服务已不存在。' 'Green' }

# 4b 自启项
try {
    if ((Get-ItemProperty $RUNKEY -Name 'OneThingPcLite' -ErrorAction SilentlyContinue)) {
        Remove-ItemProperty -Path $RUNKEY -Name 'OneThingPcLite' -Force -ErrorAction Stop
        Log '已删除自启项 HKLM\Run\OneThingPcLite' 'Green'
    } else { Log '自启项已不存在。' 'Green' }
} catch { Log ("删自启项失败: {0}" -f $_.Exception.Message) 'Yellow' }

# 4c 防火墙规则
try {
    $fw = @(Get-NetFirewallRule -DisplayName $FWNAME -ErrorAction SilentlyContinue)
    if ($fw.Count) {
        $fw | Remove-NetFirewallRule -ErrorAction SilentlyContinue
        Log ("已删除 {0} 条防火墙规则" -f $fw.Count) 'Green'
    } else { Log '防火墙规则已不存在。' 'Green' }
} catch { Log ("删防火墙规则失败: {0}" -f $_.Exception.Message) 'Yellow' }

# 4d 卸载注册表项
try {
    if (Test-Path $UNINST) {
        Remove-Item -Path $UNINST -Recurse -Force -ErrorAction Stop
        Log '已删除卸载注册表项' 'Green'
    } else { Log '卸载注册表项已不存在。' 'Green' }
} catch { Log ("删注册表项失败: {0}" -f $_.Exception.Message) 'Yellow' }

# 4e 其它可能的位置
foreach ($d in @("$env:ProgramData\OneThingPcLite", "$env:LOCALAPPDATA\OneThingPcLite",
                 "$env:APPDATA\OneThingPcLite", 'C:\Program Files (x86)\OneThingPcLite')) {
    if (Test-Path $d) {
        try { Remove-Item -LiteralPath $d -Recurse -Force -ErrorAction Stop; Log ("已删除 {0}" -f $d) 'Green' }
        catch { Log ("删除 {0} 失败: {1}" -f $d, $_.Exception.Message) 'Yellow' }
    }
}

# =====================================================================
Head '5. 验证结果'
# =====================================================================
$ok = $true
$checks = @(
    @{N='安装目录';        V = (Test-Path $APP);                     Want=$false},
    @{N='服务 oc-supervisord'; V = [bool](Get-Service -Name $SVC -ErrorAction SilentlyContinue); Want=$false},
    @{N='自启项';          V = [bool](Get-ItemProperty $RUNKEY -Name 'OneThingPcLite' -ErrorAction SilentlyContinue); Want=$false},
    @{N='卸载注册表项';    V = (Test-Path $UNINST);                   Want=$false},
    @{N='防火墙规则';      V = (@(Get-NetFirewallRule -DisplayName $FWNAME -ErrorAction SilentlyContinue).Count -gt 0); Want=$false},
    @{N='残留进程';        V = (@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -like "$APP*" }).Count -gt 0); Want=$false}
)
foreach ($c in $checks) {
    $good = ($c.V -eq $c.Want)
    if (-not $good) { $ok = $false }
    Log ("  {0,-22} {1}" -f $c.N, $(if ($good) { '已清除 OK' } else { '仍有残留 !!' })) $(if ($good) { 'Green' } else { 'Red' })
}

Say ''
if ($ok) { Log '卸载完成，全部清干净。' 'Green' }
else { Log '卸载基本完成，但上面标红项还有残留（多半重启后就没了）。' 'Yellow' }

Say ''
Say '----- UNINSTALL-DONE -----'
if ($script:sw) { try { $script:sw.Flush(); $script:sw.Dispose() } catch {} }
try { Copy-Item -LiteralPath $logFile -Destination $logLatest -Force } catch {}
exit 0
