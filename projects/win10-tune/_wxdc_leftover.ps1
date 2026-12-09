# 清理最后两处残留：HKLM\SOFTWARE\OneThingPcLite 和 %APPDATA%\onething_pc_lite
# 不加 -Yes 只查看；加了 -Yes 会先备份到 _backup 再删（可回滚）。
[CmdletBinding()]
param([switch]$Yes, [string]$LogRoot)

$ErrorActionPreference = 'Continue'
$RegKey = 'HKLM:\SOFTWARE\OneThingPcLite'
$DataDir = Join-Path $env:APPDATA 'onething_pc_lite'
$BackupDir = 'C:\更新改造\win10-tune\_backup'

if (-not $LogRoot) { $LogRoot = Join-Path $PSScriptRoot '_logs' }
if (-not (Test-Path $LogRoot)) { New-Item -ItemType Directory -Path $LogRoot -Force | Out-Null }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$logFile = Join-Path $LogRoot ("wxdc_leftover_{0}.log" -f $stamp)
$latest  = Join-Path $LogRoot 'wxdc_leftover_latest.log'
$enc = New-Object System.Text.UTF8Encoding($true)
$fs  = New-Object System.IO.FileStream($logFile, [System.IO.FileMode]::Create,
                                       [System.IO.FileAccess]::Write,
                                       [System.IO.FileShare]::ReadWrite)
$script:sw = New-Object System.IO.StreamWriter($fs, $enc); $script:sw.AutoFlush = $true
function Log { param([string]$T, [string]$C = 'Gray')
    $l = "[{0}] {1}" -f (Get-Date -Format 'HH:mm:ss'), $T
    Write-Host $l -ForegroundColor $C; try { $script:sw.WriteLine($l) } catch {} }
function Head { param([string]$T)
    foreach ($l in @('', ('=' * 66), "  $T", ('=' * 66))) {
        Write-Host $l -ForegroundColor Cyan; try { $script:sw.WriteLine($l) } catch {} } }

try {
Write-Host ''
Write-Host ('=' * 66) -ForegroundColor Cyan
Write-Host '  OneThingPcLite 最后残留清理' -ForegroundColor Cyan
Write-Host ('=' * 66) -ForegroundColor Cyan
Write-Host ("  主机 : {0}" -f $env:COMPUTERNAME)
Write-Host ("  模式 : {0}" -f $(if ($Yes) { '备份并删除' } else { '仅查看' }))
$script:sw.WriteLine("时间=$((Get-Date).ToString('s')) 模式=$(if($Yes){'EXEC'}else{'VIEW'})")

Head 'A. 注册表键 HKLM\SOFTWARE\OneThingPcLite'
if (Test-Path $RegKey) {
    $k = Get-Item $RegKey
    Log ("  存在，子键 {0} 个，值 {1} 个" -f $k.SubKeyCount, $k.ValueCount) 'Yellow'
    foreach ($n in $k.GetValueNames()) {
        $v = $k.GetValue($n)
        if ($v -is [byte[]]) { $v = '<binary {0} B>' -f $v.Length }
        Log ("    {0} = {1}" -f $n, $v) 'Gray'
    }
    foreach ($s in $k.GetSubKeyNames()) { Log ("    子键: {0}" -f $s) 'Gray' }
} else { Log '  不存在' 'Green' }

Head 'B. 目录 %APPDATA%\onething_pc_lite'
if (Test-Path $DataDir) {
    $f = @(Get-ChildItem $DataDir -Recurse -Force -File -ErrorAction SilentlyContinue)
    $sz = ($f | Measure-Object -Property Length -Sum).Sum; if (-not $sz) { $sz = 0 }
    Log ("  存在：{0} 个文件 / {1:N2} MB" -f $f.Count, ($sz / 1MB)) 'Yellow'
    Log '  顶层内容:' 'Gray'
    foreach ($x in (Get-ChildItem $DataDir -Force -ErrorAction SilentlyContinue)) {
        if ($x.PSIsContainer) {
            $c = @(Get-ChildItem $x.FullName -Recurse -Force -File -ErrorAction SilentlyContinue).Count
            Log ("    [DIR ] {0}  ({1} 个文件)" -f $x.Name, $c) 'Gray'
        } else { Log ("    [FILE] {0}  ({1} B)" -f $x.Name, $x.Length) 'Gray' }
    }
    Log '  最大的 10 个文件:' 'Gray'
    $f | Sort-Object Length -Descending | Select-Object -First 10 |
        ForEach-Object { Log ("    {0,10:N0} B  {1}" -f $_.Length, $_.FullName.Replace($DataDir, '')) 'Gray' }
} else { Log '  不存在' 'Green' }

if (-not $Yes) {
    Head '预览结束'
    Log '这是只读查看。确认后加 -Yes 才会备份并删除。' 'Yellow'
    Write-Host ''
    Write-Host '----- LEFTOVER-VIEW -----' -ForegroundColor Cyan
    $script:sw.WriteLine('----- LEFTOVER-VIEW -----')
    return
}

Head 'C. 备份'
if (-not (Test-Path $BackupDir)) { New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null }
if (Test-Path $RegKey) {
    $xml = Join-Path $BackupDir ("wxdc_sw_reg_{0}.xml" -f $stamp)
    try { & reg.exe export 'HKLM\SOFTWARE\OneThingPcLite' $xml /y | Out-Null
          if (Test-Path $xml) { Log ("  注册表已导出: {0}" -f $xml) 'Green' }
          else { Log '  注册表导出没生成文件' 'Yellow' } }
    catch { Log ("  注册表导出失败: {0}" -f $_.Exception.Message) 'Yellow' }
}
$zip = Join-Path $BackupDir ("wxdc_sw_appdata_{0}.zip" -f $stamp)
if (Test-Path $DataDir) {
    try { Compress-Archive -Path (Join-Path $DataDir '*') -DestinationPath $zip -Force -ErrorAction Stop
          Log ("  目录已打包: {0} ({1:N0} B)" -f $zip, (Get-Item $zip).Length) 'Green' }
    catch { Log ("  打包失败: {0}" -f $_.Exception.Message) 'Red' }
}

Head 'D. 删除'
if (Test-Path $RegKey) {
    try { Remove-Item -LiteralPath $RegKey -Recurse -Force -ErrorAction Stop; Log '  注册表键已删除。' 'Green' }
    catch { Log ("  删注册表键失败: {0}" -f $_.Exception.Message) 'Red' }
} else { Log '  注册表键已不存在。' 'Green' }

if (Test-Path $DataDir) {
    try { Remove-Item -LiteralPath $DataDir -Recurse -Force -ErrorAction Stop; Log '  目录已删除。' 'Green' }
    catch {
        Log ("  整目录删不掉: {0}" -f $_.Exception.Message) 'Yellow'
        $f = @(Get-ChildItem $DataDir -Recurse -Force -File -ErrorAction SilentlyContinue)
        $ok = 0
        foreach ($x in $f) { try { Remove-Item -LiteralPath $x.FullName -Force -ErrorAction Stop; $ok++ } catch {} }
        Log ("  逐个删了 {0}/{1} 个文件" -f $ok, $f.Count) 'Gray'
        Remove-Item -LiteralPath $DataDir -Recurse -Force -ErrorAction SilentlyContinue
    }
} else { Log '  目录已不存在。' 'Green' }

Head 'E. 验证'
$r = Test-Path $RegKey
$d = Test-Path $DataDir
Log ("  注册表键 HKLM\SOFTWARE\OneThingPcLite : {0}" -f $(if ($r) { '仍有残留 !!' } else { '已清除 OK' })) $(if ($r) { 'Red' } else { 'Green' })
Log ("  目录 %APPDATA%\onething_pc_lite       : {0}" -f $(if ($d) { '仍有残留 !!' } else { '已清除 OK' })) $(if ($d) { 'Red' } else { 'Green' })
if (-not $r -and -not $d) { Log '  两处残留均已清理干净。' 'Green' }

Write-Host ''
Write-Host '----- LEFTOVER-DONE -----' -ForegroundColor Cyan
$script:sw.WriteLine('----- LEFTOVER-DONE -----')
}
finally {
    try { $script:sw.Flush(); $script:sw.Dispose() } catch {}
    Copy-Item $logFile $latest -Force -ErrorAction SilentlyContinue
}
