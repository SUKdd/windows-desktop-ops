# =====================================================================
#  确认：历次开机到底走的哪种方式？
#    BootType 0x0 = 冷启动（完整引导）
#    其他值     = 从 hiberfil.sys 恢复（快速启动 / 休眠唤醒）
#  这决定了"关机再开"会不会比"重启"快很多。
# =====================================================================
$ErrorActionPreference = 'SilentlyContinue'
function Head($t) { Write-Host ''; Write-Host ('=' * 74); Write-Host "  $t"; Write-Host ('=' * 74) }

Head '1. Kernel-Boot 日志里的引导类型（最近 20 条相关事件）'
$kb = @(Get-WinEvent -LogName 'Microsoft-Windows-Kernel-Boot/Operational' -MaxEvents 200 -ErrorAction SilentlyContinue)
Write-Host ("  该日志共 {0} 条事件" -f $kb.Count)
$types = @{}
foreach ($e in $kb) {
    $x = [xml]$e.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    $bt = $d['BootType']
    if ($bt -ne $null -and $bt -ne '') {
        $key = '{0}|{1}' -f $e.Id, $bt
        if (-not $types.ContainsKey($key)) { $types[$key] = @() }
        $types[$key] += $e.TimeCreated
    }
}
Write-Host ''
Write-Host ('  {0,-8}{1,-10}{2,-22}{3}' -f '事件ID', 'BootType', '最近一次', '次数')
Write-Host '  ' + ('-' * 62)
foreach ($k in $types.Keys) {
    $parts = $k.Split('|')
    $times = $types[$k] | Sort-Object -Descending
    Write-Host ('  {0,-8}{1,-10}{2,-22}{3}' -f $parts[0], $parts[1], $times[0].ToString('MM-dd HH:mm:ss'), $times.Count)
}
Write-Host ''
Write-Host '  含义：BootType=0 表示完整冷启动；非 0 表示从 hiberfil.sys 恢复（快速启动/休眠）'
Write-Host ''
Write-Host '  最近 12 条 Kernel-Boot 事件明细:'
foreach ($e in ($kb | Sort-Object TimeCreated -Descending | Select-Object -First 12)) {
    $m = ($e.Message -replace "`r`n", ' ')
    if ($m.Length -gt 88) { $m = $m.Substring(0, 88) }
    Write-Host ("    [{0}] {1}  {2}" -f $e.Id, $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
}

Head '2. 休眠文件与快速启动的真实状态（上一条命令 Test-Path 报错，这里用 dir 复核）'
$dirOut = (& cmd.exe /c 'dir /a:h C:\hiberfil.sys' 2>&1 | Out-String)
$hasHib = ($dirOut -match 'hiberfil\.sys')
Write-Host ("  hiberfil.sys 存在 = {0}" -f $hasHib)
if ($hasHib) {
    $m = [regex]::Match($dirOut, '([\d,]+)\s+hiberfil\.sys')
    if ($m.Success) { Write-Host ("  大小 = {0} 字节 ({1:N2} GB)" -f $m.Groups[1].Value, ([double]($m.Groups[1].Value -replace ',','') / 1GB)) }
}
Write-Host ("  HiberbootEnabled（快速启动开关）= {0}" -f (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power').HiberbootEnabled)
Write-Host ''
Write-Host '  说明：Test-Path / Get-Item 对 hiberfil.sys 返回 False 是**权限问题**'
Write-Host '        （该文件 ACL 只给 SYSTEM 完全控制，管理员也读不到属性），不是文件不存在。'

Head '3. 历次开机耗时一览（把"重启"和"关机再开"分开看）'
$ev = @(Get-WinEvent -LogName 'Microsoft-Windows-Diagnostics-Performance/Operational' -MaxEvents 400 -ErrorAction SilentlyContinue)
$boots = @($ev | Where-Object { $_.Id -eq 100 } | Sort-Object TimeCreated -Descending | Select-Object -First 8)
Write-Host ('  {0,-20}{1,12}{2,12}{3,12}' -f '开机时刻', '总耗时(秒)', 'Smss(秒)', '会话1(秒)')
Write-Host ('  ' + ('-' * 56))
foreach ($b in $boots) {
    $x = [xml]$b.ToXml(); $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    Write-Host ('  {0,-20}{1,12:N1}{2,12:N1}{3,12:N1}' -f `
        $b.TimeCreated.ToString('MM-dd HH:mm:ss'),
        ([double]$d['BootTime'] / 1000), ([double]$d['BootSmssInitTime'] / 1000), ([double]$d['Session1InitDuration'] / 1000))
}
Write-Host ''
Write-Host '  关机事件（看是"重启"还是"关机"）:'
Get-WinEvent -FilterHashtable @{LogName='System'; Id=1074,109,6006,42} -MaxEvents 10 -ErrorAction SilentlyContinue |
    Sort-Object TimeCreated -Descending | Select-Object -First 8 | ForEach-Object {
        $m = ($_.Message -replace "`r`n", ' ')
        if ($m.Length -gt 76) { $m = $m.Substring(0, 76) }
        Write-Host ("    [{0}] {1}  {2}" -f $_.Id, $_.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
Write-Host ''
Write-Host '  事件 42 = 进入睡眠；41 = 意外断电；1074 = 有程序发起的关机/重启'

Write-Host ''
Write-Host '----- BOOTTYPE-DONE -----'
