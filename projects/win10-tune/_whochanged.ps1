<#
  谁动了这台机器？—— 查系统日志里的"服务启动类型被修改"事件
  ID 7040 = 服务的启动类型被更改（含 从X改为Y）
  ID 7036 = 服务状态变化（运行/停止）
  ID 7045 = 安装了新服务
  另外看 _logs 目录里有没有别的脚本跑过
#>
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

function Sec { param([string]$t) Write-Output ''; Write-Output ('=' * 70); Write-Output "  $t"; Write-Output ('=' * 70) }

Sec '最近 12 小时：服务启动类型被修改（7040）'
try {
    $ev = @(Get-WinEvent -FilterHashtable @{LogName='System'; Id=7040; StartTime=(Get-Date).AddHours(-12)} -ErrorAction SilentlyContinue |
            Sort-Object TimeCreated -Descending)
    Write-Output ("共 {0} 条" -f $ev.Count)
    foreach ($e in $ev) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 120) { $m = $m.Substring(0,120) + '...' }
        Write-Output ("  {0}  {1}" -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '最近 12 小时：安装了新服务（7045）'
try {
    $ev = @(Get-WinEvent -FilterHashtable @{LogName='System'; Id=7045; StartTime=(Get-Date).AddHours(-12)} -ErrorAction SilentlyContinue |
            Sort-Object TimeCreated -Descending)
    Write-Output ("共 {0} 条" -f $ev.Count)
    foreach ($e in $ev) {
        $m = ($e.Message -replace "`r`n", ' ')
        if ($m.Length -gt 140) { $m = $m.Substring(0,140) + '...' }
        Write-Output ("  {0}  {1}" -f $e.TimeCreated.ToString('MM-dd HH:mm:ss'), $m)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '最近 12 小时：进程创建审计（4688，若未开启审计则无）'
try {
    $ev = @(Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4688; StartTime=(Get-Date).AddHours(-12)} -ErrorAction SilentlyContinue |
            Select-Object -First 10)
    if ($ev.Count -eq 0) { Write-Output '  没有（默认未开启进程创建审计）' }
    foreach ($e in $ev) { Write-Output ("  {0}" -f $e.TimeCreated) }
} catch { Write-Output '  读不到（正常）' }

Sec '_logs 目录（看有没有别的脚本跑过）'
try {
    $d = 'C:\更新改造\win10-tune\_logs'
    if (Test-Path $d) {
        Get-ChildItem $d -File | Sort-Object LastWriteTime -Descending | ForEach-Object {
            Write-Output ("  {0}  {1,10} B  {2}" -f $_.LastWriteTime.ToString('MM-dd HH:mm:ss'), $_.Length, $_.Name)
        }
    }
    $d2 = 'C:\更新改造\win10-tune\_backup'
    if (Test-Path $d2) {
        Write-Output ''
        Write-Output '  _backup:'
        Get-ChildItem $d2 -File | Sort-Object LastWriteTime -Descending | ForEach-Object {
            Write-Output ("  {0}  {1,10} B  {2}" -f $_.LastWriteTime.ToString('MM-dd HH:mm:ss'), $_.Length, $_.Name)
        }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '网心云电脑宝 / OneThingPcLite 相关（可疑的"优化"工具）'
try {
    Write-Output '  服务:'
    Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
        Where-Object { $_.PathName -match 'OneThing|wangxin|oc-' } |
        ForEach-Object { Write-Output ("    {0,-22} {1,-9} {2}  -> {3}" -f $_.Name, $_.State, $_.StartMode, $_.PathName) }
    Write-Output '  进程:'
    Get-Process -ErrorAction SilentlyContinue |
        Where-Object { $_.ProcessName -match 'OneThing|oc-|supervisor|wangxin' } |
        ForEach-Object { Write-Output ("    {0,-26} PID={1,-7} 内存={2,8:N0} MB  启动于 {3}" -f $_.ProcessName, $_.Id, ($_.WorkingSet64/1MB), $_.StartTime) }
    Write-Output '  安装目录:'
    if (Test-Path 'C:\Program Files\OneThingPcLite') {
        Get-ChildItem 'C:\Program Files\OneThingPcLite' -Recurse -File -ErrorAction SilentlyContinue |
            Sort-Object LastWriteTime -Descending | Select-Object -First 12 |
            ForEach-Object { Write-Output ("    {0}  {1,10} B  {2}" -f $_.LastWriteTime.ToString('MM-dd HH:mm'), $_.Length, $_.FullName.Replace('C:\Program Files\OneThingPcLite','')) }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '谁在最近跑过？—— 按最后写入时间看关键目录'
try {
    foreach ($p in @('C:\更新改造\win10-tune', 'C:\Windows\Temp', $env:TEMP)) {
        Write-Output ("  [{0}]" -f $p)
        Get-ChildItem $p -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending |
            Select-Object -First 6 | ForEach-Object {
                Write-Output ("    {0}  {1}" -f $_.LastWriteTime.ToString('MM-dd HH:mm:ss'), $_.Name)
            }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Write-Output ''
Write-Output '===== 查证结束 ====='
