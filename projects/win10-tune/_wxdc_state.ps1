# -*- coding: utf-8 -*-
# 只读探针：查 OneThingPcLite 卸载后的真实残留状态。不做任何修改。
$ErrorActionPreference = 'Continue'
$SVCNAME = 'oc-supervisord'
$APPDIR  = 'C:\Program Files\OneThingPcLite'

function Line($t) { Write-Host ("=" * 66); Write-Host ("  " + $t); Write-Host ("=" * 66) }

Line 'A. 服务'
$s = Get-Service -Name $SVCNAME -ErrorAction SilentlyContinue
if ($s) {
    Write-Host ("  Get-Service  : Name={0} Status={1} StartType={2}" -f $s.Name, $s.Status, $s.StartType)
} else {
    Write-Host "  Get-Service  : 查不到"
}
$reg = "HKLM:\SYSTEM\CurrentControlSet\Services\$SVCNAME"
Write-Host ("  注册表服务键 : {0}" -f (Test-Path $reg))
if (Test-Path $reg) {
    $p = Get-ItemProperty $reg -ErrorAction SilentlyContinue
    Write-Host ("    Start      : {0}   (2=自动 3=手动 4=禁用)" -f $p.Start)
    Write-Host ("    ImagePath  : {0}" -f $p.ImagePath)
    Write-Host ("    DisplayName: {0}" -f $p.DisplayName)
}
# sc.exe query（把帮助文本和真实结果区分开）
$q = & sc.exe query $SVCNAME 2>&1 | Out-String
Write-Host "  sc query 输出:"
Write-Host ("    " + ($q.Trim() -replace "`r`n", "`r`n    "))

Line 'B. 进程'
$procs = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
           Where-Object { $_.ExecutablePath -like "$APPDIR*" })
Write-Host ("  仍在运行的进程: {0} 个" -f $procs.Count)
foreach ($p in $procs) { Write-Host ("    {0} (PID {1})" -f $p.Name, $p.ProcessId) }
$anyGulu = @(Get-Process -ErrorAction SilentlyContinue |
             Where-Object { $_.Name -match 'supervisord|plugin_|OneThing|Gulu' })
Write-Host ("  按名字匹配到的: {0} 个" -f $anyGulu.Count)
foreach ($p in $anyGulu) { Write-Host ("    {0} (PID {1}) {2}" -f $p.Name, $p.Id, $p.Path) }

Line 'C. 安装目录'
if (Test-Path $APPDIR) {
    $f = @(Get-ChildItem $APPDIR -Recurse -Force -File -ErrorAction SilentlyContinue)
    $d = @(Get-ChildItem $APPDIR -Recurse -Force -Directory -ErrorAction SilentlyContinue)
    $sz = ($f | Measure-Object -Property Length -Sum).Sum; if (-not $sz) { $sz = 0 }
    Write-Host ("  目录还在: {0} 个文件 / {1} 个目录 / {2:N1} MB" -f $f.Count, $d.Count, ($sz / 1MB))
    foreach ($x in $f) { Write-Host ("    {0}  ({1} B)" -f $x.FullName.Replace($APPDIR, ''), $x.Length) }
} else { Write-Host "  目录已删除" }

Line 'D. 其他残留点'
$rk = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
Write-Host ("  Run 自启项   : {0}" -f ([bool](Get-ItemProperty $rk -Name 'OneThingPcLite' -ErrorAction SilentlyContinue)))
Write-Host ("  卸载注册表项 : {0}" -f (Test-Path 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\OneThingPcLite'))
$fw = @(Get-NetFirewallRule -DisplayName 'Guluplugin' -ErrorAction SilentlyContinue)
Write-Host ("  防火墙规则   : {0} 条" -f $fw.Count)
foreach ($p in @("$env:ProgramData\OneThingPcLite", "$env:ProgramData\gulu", "$env:LOCALAPPDATA\OneThingPcLite", "$env:APPDATA\OneThingPcLite")) {
    if ($p -and (Test-Path $p)) { Write-Host ("  残留目录     : {0}" -f $p) }
}
$ts = @(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object { $_.TaskName -match 'OneThing|Gulu|网心' })
Write-Host ("  计划任务     : {0} 个" -f $ts.Count)
foreach ($t in $ts) { Write-Host ("    {0}" -f $t.TaskName) }

Line 'E. 最近的服务相关事件'
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddHours(-2)} -ErrorAction SilentlyContinue |
    Where-Object { $_.Id -in 7040, 7045, 7036, 7000, 7009, 7011, 7026, 7031 } |
    Select-Object -First 25 |
    ForEach-Object {
        $m = ($_.Message -replace "`r`n", ' ')
        if ($m.Length -gt 140) { $m = $m.Substring(0, 140) }
        Write-Host ("  [{0}] {1}  {2}" -f $_.Id, $_.TimeCreated.ToString('HH:mm:ss'), $m)
    }

Write-Host ''
Write-Host '----- STATE-DONE -----'
