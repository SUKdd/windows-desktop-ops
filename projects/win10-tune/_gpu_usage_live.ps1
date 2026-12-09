# 只读：两张显卡的实时占用率（到底谁在干活）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  双显卡实时占用率（只读）                     #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

$DispList = @(Get-PnpDevice -Class Display)

# ---------------------------------------------------------------- A
Sec 'A. 两张卡的 LUID（用来和性能计数器对上号）'
foreach ($DispItem in $DispList) {
    $LuidVal = (Get-PnpDeviceProperty -InstanceId $DispItem.InstanceId -KeyName 'DEVPKEY_Device_Luid' -ErrorAction SilentlyContinue).Data
    if ($null -eq $LuidVal) {
        $Txt = '(读不到)'
    } else {
        $Txt = ([string]$LuidVal + '   [' + $LuidVal.GetType().Name + ']')
    }
    Write-Host ('  ' + $DispItem.FriendlyName.PadRight(34) + ' : ' + $Txt)
}

# ---------------------------------------------------------------- B
Sec 'B. GPU Engine 实时占用率（只列非零的引擎）'
$Samples = Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
$NonZero = 0
if ($Samples) {
    foreach ($Sample in $Samples.CounterSamples) {
        if ($Sample.CookedValue -gt 0.05) {
            $NonZero++
            Write-Host ('  ' + $Sample.InstanceName)
            Write-Host ('        = ' + [math]::Round($Sample.CookedValue, 2) + ' %') -ForegroundColor Green
        }
    }
    Write-Host ('  （引擎实例总数: ' + $Samples.CounterSamples.Count + '，非零: ' + $NonZero + '）') -ForegroundColor DarkGray
} else {
    Write-Host '  读不到 GPU Engine 计数器' -ForegroundColor Yellow
}
if ($NonZero -eq 0 -and $Samples) {
    Write-Host '  >> 当前没有任何 GPU 引擎在工作（整机空闲）' -ForegroundColor DarkGray
}

# ---------------------------------------------------------------- C
Sec 'C. 按 LUID 汇总（每个适配器的总占用）'
$Agg = @{}
if ($Samples) {
    foreach ($Sample in $Samples.CounterSamples) {
        if ($Sample.InstanceName -match 'luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)') {
            $Lk = $Matches[1]
            if (-not $Agg.ContainsKey($Lk)) { $Agg[$Lk] = 0.0 }
            $Agg[$Lk] = $Agg[$Lk] + $Sample.CookedValue
        }
    }
}
if ($Agg.Count -gt 0) {
    foreach ($K in $Agg.Keys) {
        Write-Host ('  luid ' + $K + '   ->   合计 ' + [math]::Round($Agg[$K], 2) + ' %')
    }
} else {
    Write-Host '  （没有可汇总的数据）' -ForegroundColor DarkGray
}

# ---------------------------------------------------------------- D
Sec 'D. 各适配器显存占用（独显若被使用，这里会非零）'
$Mem = Get-Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
if ($Mem) {
    foreach ($Sample in $Mem.CounterSamples) {
        $Mb = [math]::Round($Sample.CookedValue / 1MB, 1)
        if ($Mb -gt 0.1) {
            Write-Host ('  ' + $Sample.InstanceName.PadRight(46) + ' : ' + $Mb + ' MB')
        }
    }
} else {
    Write-Host '  读不到 GPU Adapter Memory 计数器' -ForegroundColor Yellow
}

# ---------------------------------------------------------------- E
Sec 'E. 系统显存总览'
$Mem2 = Get-Counter '\GPU Adapter Memory(*)\Total Committed' -ErrorAction SilentlyContinue
if ($Mem2) {
    foreach ($Sample in $Mem2.CounterSamples) {
        Write-Host ('  ' + $Sample.InstanceName.PadRight(46) + ' : ' + [math]::Round($Sample.CookedValue / 1MB, 1) + ' MB')
    }
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
