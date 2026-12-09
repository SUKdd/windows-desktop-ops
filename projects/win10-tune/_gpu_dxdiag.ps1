# 用 dxdiag 枚举 DirectX 显示适配器（需在会话 1 执行）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

$Out = 'C:\更新改造\win10-tune\_dxdiag_out.txt'
Remove-Item $Out -Force -ErrorAction SilentlyContinue

Write-Host '启动 dxdiag（后台，最多等 90 秒）...' -ForegroundColor DarkGray
Start-Process -FilePath 'C:\Windows\System32\dxdiag.exe' -ArgumentList ('/t ' + $Out) -WindowStyle Hidden

$Waited = 0
$LastSize = -1
while ($Waited -lt 90) {
    Start-Sleep -Seconds 2
    $Waited += 2
    if (Test-Path $Out) {
        $SizeNow = (Get-Item $Out).Length
        if ($SizeNow -gt 0 -and $SizeNow -eq $LastSize) { break }
        $LastSize = $SizeNow
    }
}

if (-not (Test-Path $Out)) {
    Write-Host 'dxdiag 没有生成输出文件（可能被策略拦或超时）' -ForegroundColor Red
    exit 1
}
Write-Host ('输出文件: ' + (Get-Item $Out).Length + ' B，等待约 ' + $Waited + ' 秒')

# 读取（dxdiag 输出通常是 UTF-16 LE）
$Bytes = [IO.File]::ReadAllBytes($Out)
if ($Bytes.Length -gt 2 -and $Bytes[0] -eq 0xFF -and $Bytes[1] -eq 0xFE) {
    $Text = [Text.Encoding]::Unicode.GetString($Bytes)
} elseif ($Bytes.Length -gt 3 -and $Bytes[0] -eq 0xEF -and $Bytes[1] -eq 0xBB -and $Bytes[2] -eq 0xBF) {
    $Text = [Text.Encoding]::UTF8.GetString($Bytes, 3, $Bytes.Length - 3)
} else {
    $Text = [Text.Encoding]::Default.GetString($Bytes)
}
$Lines = $Text -split "\r?\n"

Sec 'DirectX 显示适配器（dxdiag 枚举结果）'
$InDisplay = $false
$CardCount = 0
foreach ($Line in $Lines) {
    $T = $Line.Trim()
    if ($T -match '^Display Devices') { $InDisplay = $true; continue }
    if ($T -match '^Sound Devices|^Input Devices|^DirectShow|^System Devices') { $InDisplay = $false }
    if (-not $InDisplay) { continue }
    if ($T -match '^Card name') {
        $CardCount++
        Write-Host ''
        Write-Host ('  --- 第 ' + $CardCount + ' 张卡 ---') -ForegroundColor Green
    }
    if ($T -match '^(Card name|Chip type|Display Memory|Dedicated Memory|Shared Memory|Driver Version|Driver Model|DDI Version|Feature Levels|Driver Name|Monitor Model|Current Mode|Display Topology)') {
        Write-Host ('  ' + $T)
    }
}
Write-Host ''
Write-Host ('  >>> dxdiag 枚举到的显示适配器数量 = ' + $CardCount) -ForegroundColor Cyan

Sec '对照：GPU 计数器里的适配器'
$MemAll = Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
if ($MemAll) {
    foreach ($Sample in $MemAll.CounterSamples) { Write-Host ('  ' + $Sample.InstanceName) }
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
