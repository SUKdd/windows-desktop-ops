<#
  需要管理员权限执行（由「一键开启AIDA64数据输出.bat」双击触发）：
    1) 关闭 AIDA64（先 WM_CLOSE，20 秒没退再强杀）
    2) 调 patch_ini.py 改 ini（会自动备份）
    3) 给 8777 加一条「仅本地子网」的入站放行规则
    4) 重新启动 AIDA64
    5) 写回执文件给非管理员侧的 Agent 读
  所有动作都有备份 + 回滚脚本。
#>
$ErrorActionPreference = 'Continue'
$Stamp   = Get-Date -Format 'yyyyMMdd_HHmmss'
$Root    = Split-Path -Parent $MyInvocation.MyCommand.Path
$BakDir  = Join-Path $Root '_backup'
$LogFile = Join-Path $Root 'elevate_aida.log'
$Result  = Join-Path $Root 'elevate_aida.result.txt'
$Py      = 'C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\python.exe'
$Patch   = Join-Path $Root 'patch_ini.py'

if (-not (Test-Path $BakDir)) { New-Item -ItemType Directory -Path $BakDir -Force | Out-Null }
foreach ($f in @($LogFile, $Result)) { if (Test-Path $f) { Remove-Item $f -Force } }

function Say([string]$m) {
    $line = ('[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $m)
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    Write-Host $line
}

$AidaExe = 'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.exe'

Say '=== 开始 ==='
Say ('当前是管理员: ' + (New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))

# ---------- 1) 关闭 AIDA64 ----------
$p = Get-Process aida64 -ErrorAction SilentlyContinue
if ($p) {
    Say ('关闭 AIDA64（PID ' + (($p | ForEach-Object { $_.Id }) -join ',') + '），先发 WM_CLOSE')
    foreach ($q in $p) { try { $q.CloseMainWindow() | Out-Null } catch {} }
    $deadline = (Get-Date).AddSeconds(20)
    while ((Get-Date) -lt $deadline -and (Get-Process aida64 -ErrorAction SilentlyContinue)) { Start-Sleep -Milliseconds 500 }
    if (Get-Process aida64 -ErrorAction SilentlyContinue) {
        Say 'WM_CLOSE 没关掉，强制结束'
        Stop-Process -Name aida64 -Force -ErrorAction SilentlyContinue
        Start-Sleep -Seconds 3
    }
    if (Get-Process aida64 -ErrorAction SilentlyContinue) {
        Say '!! 仍无法结束 AIDA64，中止（否则 ini 会被它覆盖）'
        'STATUS=FAIL_PROC_STILL_RUNNING' | Set-Content -Path $Result -Encoding UTF8
        exit 1
    }
}
Say 'AIDA64 已退出'

# ---------- 2) 改 ini ----------
$out = & $Py $Patch --apply 2>&1 | Out-String
Say '--- patch_ini.py 输出 ---'
Say $out.Trim()

# ---------- 3) 防火墙规则 ----------
$fwOk = 'OK'
try {
    Remove-NetFirewallRule -DisplayName 'AIDA64 DeskMon 8777' -ErrorAction SilentlyContinue
    New-NetFirewallRule -DisplayName 'AIDA64 DeskMon 8777' -Direction Inbound -Action Allow `
        -Protocol TCP -LocalPort 8777 -RemoteAddress LocalSubnet -Profile Any `
        -Description '台式机传感器看板（仅本地子网）' | Out-Null
    Say '防火墙规则已添加：TCP 8777，仅本地子网'
} catch {
    Say ('防火墙规则失败: ' + $_.Exception.Message)
    $fwOk = 'FAIL'
}

# ---------- 4) 重启 AIDA64 ----------
Start-Process -FilePath $AidaExe
Start-Sleep -Seconds 10
$running = [bool](Get-Process aida64 -ErrorAction SilentlyContinue)
Say ('AIDA64 已启动: ' + $running)

# ---------- 5) 回执 + 回滚脚本 ----------
$iniBak = (Get-ChildItem $BakDir -Filter 'aida64.ini.*' -ErrorAction SilentlyContinue |
           Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
$undo = @"
# 回滚：关 AIDA64 -> 还原 aida64.ini -> 删防火墙规则 -> 重开 AIDA64
`$ErrorActionPreference='Continue'
Stop-Process -Name aida64 -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 3
Copy-Item -LiteralPath '$iniBak' -Destination 'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.ini' -Force
Remove-NetFirewallRule -DisplayName 'AIDA64 DeskMon 8777' -ErrorAction SilentlyContinue
Start-Process '$AidaExe'
Write-Host '已回滚'
"@
$undoPath = Join-Path $BakDir ('UNDO_' + $Stamp + '.ps1')
[IO.File]::WriteAllText($undoPath, $undo, (New-Object Text.UTF8Encoding($true)))
Say ('回滚脚本 -> ' + $undoPath)

@(
    'STATUS=OK'
    ('INI_BACKUP=' + $iniBak)
    ('UNDO=' + $undoPath)
    ('FW=' + $fwOk)
    ('AIDA_RUNNING=' + $running)
) | Set-Content -Path $Result -Encoding UTF8
Say '=== 结束 ==='
