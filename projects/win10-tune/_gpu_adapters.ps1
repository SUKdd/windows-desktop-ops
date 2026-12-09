# 只读：GPU 计数器里到底注册了几个适配器 + 负载测试
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  独显是否进入图形运行时（只读）               #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

# ---------------------------------------------------------------- A
Sec 'A. GPU Adapter Memory 的全部实例（不过滤 0 值）'
$MemAll = Get-Counter '\GPU Adapter Memory(*)\*' -ErrorAction SilentlyContinue
$AdapterSet = @{}
if ($MemAll) {
    foreach ($Sample in $MemAll.CounterSamples) {
        $Parts = $Sample.Path.Split('\')
        $CounterName = $Parts[$Parts.Length - 1]
        Write-Host ('  ' + $Sample.InstanceName.PadRight(46) + ' ' + $CounterName.PadRight(18) + ' = ' + [math]::Round($Sample.CookedValue / 1MB, 2) + ' MB')
        if ($Sample.InstanceName -match 'luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)') {
            $AdapterSet[$Matches[1]] = $true
        }
    }
} else {
    Write-Host '  读不到 GPU Adapter Memory' -ForegroundColor Yellow
}
Write-Host ''
Write-Host ('  >> GPU 计数器里的适配器（luid）数量: ' + $AdapterSet.Count) -ForegroundColor Cyan
foreach ($K in $AdapterSet.Keys) { Write-Host ('       ' + $K) }

# ---------------------------------------------------------------- B
Sec 'B. GPU Engine 里的适配器（luid 去重）'
$Eng = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
$LuidSet = @{}
if ($Eng) {
    foreach ($Sample in $Eng.CounterSamples) {
        if ($Sample.InstanceName -match 'luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)') {
            $LuidSet[$Matches[1]] = $true
        }
    }
}
foreach ($K in $LuidSet.Keys) { Write-Host ('  ' + $K) }
Write-Host ('  >> 共 ' + $LuidSet.Count + ' 个适配器有 GPU 引擎实例')

# ---------------------------------------------------------------- C
Sec 'C. 负载测试（看计数器是否真的会动）'
$Winsat = 'C:\Windows\System32\winsat.exe'
if (Test-Path $Winsat) {
    Write-Host '  起 winsat dwm 作为 GPU 负载...' -ForegroundColor DarkGray
    Start-Process -FilePath $Winsat -ArgumentList 'dwm' -WindowStyle Hidden
    Start-Sleep -Seconds 4

    $Peak = @{}
    for ($Round = 1; $Round -le 8; $Round++) {
        $Snap = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
        if ($Snap) {
            foreach ($Sample in $Snap.CounterSamples) {
                if ($Sample.InstanceName -match 'luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)') {
                    $Lk = $Matches[1]
                    if (-not $Peak.ContainsKey($Lk)) { $Peak[$Lk] = 0.0 }
                    if ($Sample.CookedValue -gt $Peak[$Lk]) { $Peak[$Lk] = $Sample.CookedValue }
                }
            }
        }
        Start-Sleep -Milliseconds 900
    }
    Write-Host ''
    Write-Host '  负载期间各适配器峰值占用：' -ForegroundColor Cyan
    foreach ($K in $Peak.Keys) {
        $Pct = [math]::Round($Peak[$K], 2)
        $Col = if ($Pct -gt 1) { 'Green' } else { 'DarkGray' }
        Write-Host ('    luid ' + $K + '  ->  峰值 ' + $Pct + ' %') -ForegroundColor $Col
    }
} else {
    Write-Host '  [无] 没有 winsat.exe（LTSC 可能精简了），跳过负载测试' -ForegroundColor Yellow
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
