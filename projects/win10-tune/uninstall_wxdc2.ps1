# =====================================================================
#  卸载 网心云电脑宝（OneThingPcLite）  —— 修正版 v2
#
#  v1 的 bug：脚本里 $svc 和 $SVC 在 PowerShell 中是同一个变量
#  （变量名不区分大小写），第 131 行的 CimInstance 把 $SVC 覆盖掉，
#  第 145 行又置成 $null，导致 `sc.exe delete $SVC` 变成无参的
#  `sc delete`，只打印帮助文本。服务从未被停/禁/删，看门狗（事件 7031）
#  反复重启 supervisord，把插件进程全拉回来，文件一直占用删不掉。
#
#  v2 的正确顺序：
#    停服务 → 禁服务 → 删服务 → 杀进程 → 删目录 → 锁定的文件登记到
#    重启后删除（MoveFileEx / PendingFileRenameOperations）
#
#  本版所有服务相关变量统一用 $SvcName / $SvcObj，不再有大小写碰撞。
# =====================================================================
[CmdletBinding()]
param(
    [switch]$Yes,            # 不加 -Yes 只预览，不删任何东西
    [string]$LogRoot
)

$ErrorActionPreference = 'Continue'

$SvcName = 'oc-supervisord'
$AppDir  = 'C:\Program Files\OneThingPcLite'
$RunKey  = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
$UninKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OneThingPcLite'
$FwName  = 'Guluplugin'
$SvcReg  = "HKLM:\SYSTEM\CurrentControlSet\Services\$SvcName"

# ---------------------------------------------------------------------
#  日志
# ---------------------------------------------------------------------
if (-not $LogRoot) {
    $LogRoot = Join-Path $PSScriptRoot '_logs'
}
if (-not (Test-Path $LogRoot)) { New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null }
$stamp   = Get-Date -Format 'yyyyMMdd_HHmmss'
$logFile = Join-Path $LogRoot ("uninstall_wxdc2_{0}.log" -f $stamp)
$latest  = Join-Path $LogRoot 'uninstall_wxdc2_latest.log'
$enc = New-Object System.Text.UTF8Encoding($true)
$fs  = New-Object System.IO.FileStream($logFile, [System.IO.FileMode]::Create,
                                       [System.IO.FileAccess]::Write,
                                       [System.IO.FileShare]::ReadWrite)
$script:sw = New-Object System.IO.StreamWriter($fs, $enc)
$script:sw.AutoFlush = $true

function Log {
    param([string]$Text, [string]$Color = 'Gray')
    $line = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $Text
    Write-Host $line -ForegroundColor $Color
    try { $script:sw.WriteLine($line) } catch {}
}
function Head { param([string]$T)
    $bar = '=' * 66
    foreach ($l in @('', $bar, "  $T", $bar)) {
        Write-Host $l -ForegroundColor Cyan
        try { $script:sw.WriteLine($l) } catch {}
    }
}
function Save-Log { try { $script:sw.Flush(); $script:sw.Dispose() } catch {}
    Copy-Item $logFile $latest -Force -ErrorAction SilentlyContinue }

$isAdmin = ([Security.Principal.WindowsPrincipal] `
            [Security.Principal.WindowsIdentity]::GetCurrent()
           ).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

try {
Write-Host ''
Write-Host '==================================================================' -ForegroundColor Cyan
Write-Host '  卸载 网心云电脑宝（OneThingPcLite）  v2' -ForegroundColor Cyan
Write-Host '==================================================================' -ForegroundColor Cyan
Write-Host ("  时间   : {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Host ("  主机   : {0}" -f $env:COMPUTERNAME)
Write-Host ("  管理员 : {0}" -f $isAdmin)
Write-Host ("  日志   : {0}" -f $logFile)
Write-Host ("  模式   : {0}" -f $(if ($Yes) { '执行删除' } else { '仅预览（不加 -Yes 不删任何东西）' }))
$script:sw.WriteLine("时间=$((Get-Date).ToString('s')) 主机=$env:COMPUTERNAME 管理员=$isAdmin 模式=$(if($Yes){'EXEC'}else{'PREVIEW'})")

# =====================================================================
Head '0. 当前状态（修改前）'
# =====================================================================
$SvcObj = Get-Service -Name $SvcName -ErrorAction SilentlyContinue
if ($SvcObj) {
    Log ("服务 {0}: Status={1} StartType={2}" -f $SvcName, $SvcObj.Status, $SvcObj.StartType) 'Yellow'
} else { Log ("服务 {0}: 不存在" -f $SvcName) 'Gray' }
Log ("服务注册表键存在: {0}" -f (Test-Path $SvcReg))

$ProcsNow = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
              Where-Object { $_.ExecutablePath -like "$AppDir*" })
Log ("运行中的相关进程: {0} 个" -f $ProcsNow.Count) 'Yellow'
foreach ($pr in $ProcsNow) { Log ("   {0} (PID {1})" -f $pr.Name, $pr.ProcessId) 'Gray' }

$FilesNow = @(Get-ChildItem $AppDir -Recurse -Force -File -ErrorAction SilentlyContinue)
$SizeNow  = ($FilesNow | Measure-Object -Property Length -Sum).Sum; if (-not $SizeNow) { $SizeNow = 0 }
Log ("安装目录: {0} 个文件 / {1:N1} MB" -f $FilesNow.Count, ($SizeNow / 1MB)) 'Yellow'

# =====================================================================
Head '1. 停用服务（必须在杀进程之前）'
# =====================================================================
if (-not $Yes) {
    Log '预览模式：跳过停服务/删服务/删文件。' 'Gray'
}

if ($Yes) {
    $ScExe = Join-Path $env:SystemRoot 'System32\sc.exe'
    if (-not (Test-Path $ScExe)) { $ScExe = 'sc.exe' }

    # 1a 先禁用，避免它随开机/失败恢复再起来
    $r1 = & $ScExe config $SvcName start= disabled 2>&1
    Log ("sc config start= disabled -> {0}" -f (($r1 | Out-String).Trim() -replace "`r`n", ' | ')) 'Gray'

    # 1b 停服务
    $r2 = & $ScExe stop $SvcName 2>&1
    Log ("sc stop -> {0}" -f (($r2 | Out-String).Trim() -replace "`r`n", ' | ')) 'Gray'

    # 等它真的停下（最多 30 秒）
    $stopped = $false
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 2
        $chk = Get-Service -Name $SvcName -ErrorAction SilentlyContinue
        if (-not $chk -or $chk.Status -eq 'Stopped') { $stopped = $true; break }
    }
    if ($stopped) { Log '服务已停止。' 'Green' } else { Log '服务 30 秒内没停下，继续往下走。' 'Yellow' }

    # 1c 删除服务（这才是 v1 真正漏掉的一步）
    $r3 = & $ScExe delete $SvcName 2>&1
    Log ("sc delete -> {0}" -f (($r3 | Out-String).Trim() -replace "`r`n", ' | ')) 'Gray'
    Start-Sleep -Seconds 2

    # 1d 校验：以注册表键为准（Get-Service 对"标记为删除"的服务还会短暂显示）
    if (Test-Path $SvcReg) {
        Log '服务注册表键仍在，直接删注册表键（兜底）。' 'Yellow'
        try {
            Remove-Item -LiteralPath $SvcReg -Recurse -Force -ErrorAction Stop
            Log '服务注册表键已删除。' 'Green'
        } catch { Log ("删服务注册表键失败: {0}" -f $_.Exception.Message) 'Red' }
    } else { Log '服务注册表键已消失（sc delete 生效）。' 'Green' }
}

# =====================================================================
Head '2. 结束进程（服务已停，看门狗不会再拉起来）'
# =====================================================================
if ($Yes) {
    for ($round = 1; $round -le 3; $round++) {
        $list = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
                  Where-Object { $_.ExecutablePath -like "$AppDir*" })
        if (-not $list.Count) { Log ("第 {0} 轮：已无相关进程。" -f $round) 'Green'; break }
        Log ("第 {0} 轮：结束 {1} 个进程" -f $round, $list.Count)
        foreach ($pr in $list) {
            try {
                Stop-Process -Id $pr.ProcessId -Force -ErrorAction Stop
                Log ("   已结束 {0} (PID {1})" -f $pr.Name, $pr.ProcessId) 'Gray'
            } catch { Log ("   结束 {0} (PID {1}) 失败: {2}" -f $pr.Name, $pr.ProcessId, $_.Exception.Message) 'Yellow' }
        }
        Start-Sleep -Seconds 3
    }
} else { Log '预览模式：跳过。' 'Gray' }

# =====================================================================
Head '3. 删除安装目录'
# =====================================================================
$Pending = New-Object System.Collections.Generic.List[string]
if ($Yes) {
    if (Test-Path $AppDir) {
        $f = @(Get-ChildItem $AppDir -Recurse -Force -File -ErrorAction SilentlyContinue)
        $sz = ($f | Measure-Object -Property Length -Sum).Sum; if (-not $sz) { $sz = 0 }
        Log ("目录内 {0} 个文件 / {1:N1} MB，开始删除..." -f $f.Count, ($sz / 1MB))
        try {
            Remove-Item -LiteralPath $AppDir -Recurse -Force -ErrorAction Stop
            Log '整个目录已删除。' 'Green'
        } catch {
            Log ("整目录删除失败: {0}" -f $_.Exception.Message) 'Yellow'
            $ok = 0; $fail = @()
            foreach ($x in $f) {
                try { Remove-Item -LiteralPath $x.FullName -Force -ErrorAction Stop; $ok++ }
                catch { $fail += $x.FullName }
            }
            Log ("  逐个删除成功 {0}/{1} 个" -f $ok, $f.Count) 'Gray'
            try { Remove-Item -LiteralPath $AppDir -Recurse -Force -ErrorAction SilentlyContinue } catch {}
            # 还删不掉的，登记到"重启后删除"
            if ($fail.Count) {
                Log ("  有 {0} 个文件被占用，登记到重启后自动删除。" -f $fail.Count) 'Yellow'
                Add-Type -Namespace WbNative -Name File -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
public static extern bool MoveFileEx(string lpExistingFileName, string lpNewFileName, int dwFlags);
'@ -ErrorAction SilentlyContinue
                foreach ($p in $fail) {
                    $okMove = $false
                    try { $okMove = [WbNative.File]::MoveFileEx($p, $null, 4) } catch {}
                    if ($okMove) { $Pending.Add($p); Log ("   已登记: {0}" -f $p) 'Gray' }
                    else { Log ("   登记失败: {0}" -f $p) 'Red' }
                }
                # 目录本身也登记一下（空目录重启后可删）
                try { [void][WbNative.File]::MoveFileEx($AppDir, $null, 4) } catch {}
            }
        }
    } else { Log '目录已经不在了。' 'Green' }
} else { Log '预览模式：跳过。' 'Gray' }

# =====================================================================
Head '4. 清理其他残留点'
# =====================================================================
if ($Yes) {
    # 4a 任何 ImagePath 指向该目录的服务（不止 oc-supervisord）
    $others = @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue |
        ForEach-Object {
            $ip = (Get-ItemProperty $_.PSPath -Name ImagePath -ErrorAction SilentlyContinue).ImagePath
            if ($ip -like "*OneThingPcLite*") { [PSCustomObject]@{ Key = $_.PSChildName; Image = $ip } }
        })
    if ($others.Count) {
        foreach ($o in $others) {
            Log ("发现其它指向该目录的服务: {0} -> {1}" -f $o.Key, $o.Image) 'Yellow'
            try {
                & (Join-Path $env:SystemRoot 'System32\sc.exe') delete $o.Key 2>&1 | Out-Null
                if (Test-Path ("HKLM:\SYSTEM\CurrentControlSet\Services\" + $o.Key)) {
                    Remove-Item -LiteralPath ("HKLM:\SYSTEM\CurrentControlSet\Services\" + $o.Key) -Recurse -Force -ErrorAction SilentlyContinue
                }
                Log ("   已清理 {0}" -f $o.Key) 'Green'
            } catch { Log ("   清理 {0} 失败: {1}" -f $o.Key, $_.Exception.Message) 'Yellow' }
        }
    } else { Log '没有其它指向该目录的服务。' 'Green' }

    # 4b 自启项
    if (Get-ItemProperty $RunKey -Name 'OneThingPcLite' -ErrorAction SilentlyContinue) {
        Remove-ItemProperty -Path $RunKey -Name 'OneThingPcLite' -Force -ErrorAction SilentlyContinue
        Log '已删除自启项 HKLM\Run\OneThingPcLite' 'Green'
    } else { Log '自启项已不存在。' 'Green' }

    # 4c 防火墙规则
    $fw = @(Get-NetFirewallRule -DisplayName $FwName -ErrorAction SilentlyContinue)
    if ($fw.Count) { $fw | Remove-NetFirewallRule -ErrorAction SilentlyContinue; Log ("已删除 {0} 条防火墙规则" -f $fw.Count) 'Green' }
    else { Log '防火墙规则已不存在。' 'Green' }

    # 4d 卸载注册表项
    if (Test-Path $UninKey) {
        Remove-Item -LiteralPath $UninKey -Recurse -Force -ErrorAction SilentlyContinue
        Log '已删除卸载注册表项。' 'Green'
    } else { Log '卸载注册表项已不存在。' 'Green' }

    # 4e 数据目录
    $cands = @(
        (Join-Path $env:ProgramData 'OneThingPcLite'),
        (Join-Path $env:ProgramData 'gulu'),
        (Join-Path $env:ProgramData 'Gulu'),
        (Join-Path $env:LOCALAPPDATA 'OneThingPcLite'),
        (Join-Path $env:APPDATA 'OneThingPcLite')
    )
    $hit = 0
    foreach ($c in $cands) {
        if ($c -and (Test-Path $c)) {
            try { Remove-Item -LiteralPath $c -Recurse -Force -ErrorAction Stop; Log ("已删除数据目录 {0}" -f $c) 'Green'; $hit++ }
            catch { Log ("数据目录删不掉（可能被占用）: {0} -> {1}" -f $c, $_.Exception.Message) 'Yellow' }
        }
    }
    if (-not $hit) { Log '没有额外数据目录残留。' 'Green' }

    # 4f 计划任务
    $ts = @(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -match 'OneThing|Gulu|网心' })
    if ($ts.Count) {
        foreach ($t in $ts) { try { Unregister-ScheduledTask -TaskName $t.TaskName -Confirm:$false -ErrorAction Stop; Log ("已删除计划任务 {0}" -f $t.TaskName) 'Green' } catch {} }
    } else { Log '没有相关计划任务。' 'Green' }
} else { Log '预览模式：跳过。' 'Gray' }

# =====================================================================
Head '5. 验证结果'
# =====================================================================
$vSvc   = Get-Service -Name $SvcName -ErrorAction SilentlyContinue
$vReg   = Test-Path $SvcReg
$vDir   = Test-Path $AppDir
$vFiles = @(Get-ChildItem $AppDir -Recurse -Force -File -ErrorAction SilentlyContinue)
$vProc  = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.ExecutablePath -like "$AppDir*" })
$vRun   = [bool](Get-ItemProperty $RunKey -Name 'OneThingPcLite' -ErrorAction SilentlyContinue)
$vUnin  = Test-Path $UninKey
$vFw    = @(Get-NetFirewallRule -DisplayName $FwName -ErrorAction SilentlyContinue).Count

function V { param([string]$Label, [bool]$Bad)
    if ($Bad) { Log ("  {0,-22} 仍有残留 !!" -f $Label) 'Red' } else { Log ("  {0,-22} 已清除 OK" -f $Label) 'Green' }
}
V '服务(Get-Service)'   ([bool]$vSvc)
V '服务(注册表键)'      $vReg
V '安装目录'            $vDir
V '目录内文件'          ([bool]($vFiles.Count -gt 0))
V '残留进程'            ([bool]($vProc.Count -gt 0))
V 'Run 自启项'          $vRun
V '卸载注册表项'        $vUnin
V '防火墙规则'          ([bool]($vFw -gt 0))

Log ("  目录内剩余文件: {0} 个" -f $vFiles.Count)
Log ("  残留进程: {0} 个" -f $vProc.Count)

if ($Pending.Count) {
    Log ("  已登记重启后删除: {0} 个文件" -f $Pending.Count) 'Yellow'
    $pfro = 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager'
    $cur = (Get-ItemProperty $pfro -Name PendingFileRenameOperations -ErrorAction SilentlyContinue).PendingFileRenameOperations
    Log ("  PendingFileRenameOperations 现有条目: {0}" -f @($cur).Count) 'Gray'
}

$allClean = (-not $vSvc) -and (-not $vReg) -and (-not $vDir) -and (-not $vProc) -and (-not $vRun) -and (-not $vUnin) -and (-not $vFw)
if ($allClean) { Log '全部清除干净。' 'Green' }
elseif ($Pending.Count) { Log '主体已清除；剩余被占用的文件已登记，重启后会自动消失。' 'Yellow' }
else { Log '仍有残留，见上面标红项。' 'Yellow' }

Write-Host ''
Write-Host '----- UNINSTALL-DONE -----' -ForegroundColor Cyan
$script:sw.WriteLine('----- UNINSTALL-DONE -----')
}
finally {
    Save-Log
}
