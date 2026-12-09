# 只读：GPU 引擎累计运行时间 + AMD 可切换显卡配置
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  独显使用痕迹 + PX 配置（只读）               #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

# ---------------------------------------------------------------- 开机时长
$Boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$UpSec = [math]::Round(((Get-Date) - $Boot).TotalSeconds, 0)
Write-Host ''
Write-Host ('  本次开机于: ' + $Boot + '    已运行 ' + $UpSec + ' 秒')

# ---------------------------------------------------------------- 累计运行时间
Sec '1. GPU 引擎累计运行时间（从开机至今，每个适配器合计）'
$Agg = @{}
$Snap = Get-Counter '\GPU Engine(*)\Running Time' -ErrorAction SilentlyContinue
if ($Snap) {
    foreach ($Item in $Snap.CounterSamples) {
        if ($Item.InstanceName -match 'luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)') {
            $Lk = $Matches[1]
            if (-not $Agg.ContainsKey($Lk)) { $Agg[$Lk] = 0.0 }
            $Agg[$Lk] = $Agg[$Lk] + $Item.CookedValue
        }
    }
}
if ($Agg.Count -gt 0) {
    foreach ($K in $Agg.Keys) {
        $Secs = [math]::Round($Agg[$K] / 10000000, 1)
        $Pct = if ($UpSec -gt 0) { [math]::Round(100 * $Secs / $UpSec, 1) } else { 0 }
        Write-Host ('  luid ' + $K + '  累计运行 ' + $Secs + ' 秒   (约占开机时长的 ' + $Pct + '%)') -ForegroundColor Green
    }
} else {
    Write-Host '  读不到 Running Time 计数器' -ForegroundColor Yellow
}

# ---------------------------------------------------------------- 有多少个引擎实例
Sec '2. GPU 引擎实例总数（按适配器分）'
if ($Snap) {
    $PerLuid = @{}
    foreach ($Item in $Snap.CounterSamples) {
        if ($Item.InstanceName -match 'luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)') {
            $Lk = $Matches[1]
            if (-not $PerLuid.ContainsKey($Lk)) { $PerLuid[$Lk] = 0 }
            $PerLuid[$Lk] = $PerLuid[$Lk] + 1
        }
    }
    foreach ($K in $PerLuid.Keys) {
        Write-Host ('  luid ' + $K + '  ->  ' + $PerLuid[$K] + ' 个引擎实例')
    }
}

# ---------------------------------------------------------------- AMD PX 配置
Sec '3. AMD / ATI 注册表（可切换显卡的全局设置藏在这里）'
foreach ($Root in @('HKLM:\SOFTWARE\ATI Technologies', 'HKLM:\SOFTWARE\AMD', 'HKLM:\SOFTWARE\WOW6432Node\ATI Technologies', 'HKLM:\SOFTWARE\WOW6432Node\AMD')) {
    if (Test-Path $Root) {
        Write-Host ('  [有] ' + $Root) -ForegroundColor Green
        foreach ($Sub in @(Get-ChildItem $Root -ErrorAction SilentlyContinue | Select-Object -First 25)) {
            Write-Host ('        ' + $Sub.PSChildName) -ForegroundColor DarkGray
        }
    } else {
        Write-Host ('  [无] ' + $Root) -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------- 显存对照
Sec '4. 两个适配器报告的内存（核显 vs 统一适配器）'
$MemDed = Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
$MemSha = Get-Counter '\GPU Adapter Memory(*)\Shared Usage' -ErrorAction SilentlyContinue
if ($MemDed) {
    foreach ($Item in $MemDed.CounterSamples) {
        Write-Host ('  专用显存占用: ' + $Item.InstanceName + ' = ' + [math]::Round($Item.CookedValue / 1MB, 2) + ' MB')
    }
}
if ($MemSha) {
    foreach ($Item in $MemSha.CounterSamples) {
        Write-Host ('  共享显存占用: ' + $Item.InstanceName + ' = ' + [math]::Round($Item.CookedValue / 1MB, 2) + ' MB')
    }
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
