# _edge_gpu_now.ps1  -- 只读：Edge 正在运行时，独显到底有没有被用上
# 走直播台执行（会话 1）。禁止用 Test-NetConnection / Win32_VideoController（会卡死直播台）。
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

Say '========== A. Edge 进程 =========='
$edge = @(Get-Process msedge -ErrorAction SilentlyContinue)
if ($edge.Count -gt 0) {
    $sum = ($edge | Measure-Object -Property WorkingSet64 -Sum).Sum
    Say ("msedge.exe 进程数 = {0}   合计内存 = {1:N0} MB" -f $edge.Count, ($sum / 1MB))
    $edge | Sort-Object WorkingSet64 -Descending | Select-Object -First 6 | ForEach-Object {
        Say ("   PID {0,-6} {1,8:N0} MB  Session={2}" -f $_.Id, ($_.WorkingSet64 / 1MB), $_.SessionId)
    }
} else {
    Say 'msedge.exe 当前没在跑（下面几条仍然有意义）'
}

Say ''
Say '========== B. 图形相关进程 =========='
$names = @('msedge', 'dwm', 'explorer', 'atieclxx', 'atiesrxx', 'CCC', 'igfxEM', 'igfxHK', 'igfxtray')
foreach ($n in $names) {
    $p = @(Get-Process $n -ErrorAction SilentlyContinue)
    if ($p.Count -gt 0) {
        $ids = ($p | Select-Object -First 8 | ForEach-Object { $_.Id }) -join ','
        Say ("  {0,-10} 运行中 x{1}  PID={2}" -f $n, $p.Count, $ids)
    } else {
        Say ("  {0,-10} 未运行" -f $n)
    }
}

Say ''
Say '========== C. GPU 引擎计数器（旁证，本机可能不可信）=========='
try {
    $c = Get-Counter -Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction Stop
    $s = @($c.CounterSamples)
    $nz = @($s | Where-Object { $_.CookedValue -gt 0 })
    Say ("样本 {0} 个，非零 {1} 个" -f $s.Count, $nz.Count)
    if ($nz.Count -gt 0) {
        $nz | Sort-Object CookedValue -Descending | Select-Object -First 15 | ForEach-Object {
            Say ("   {0,-70} {1,7:N2}%" -f $_.InstanceName, $_.CookedValue)
        }
    }
} catch { Say ("取不到 GPU Engine 计数器: " + $_.Exception.Message) }

try {
    $rt = Get-Counter -Counter '\GPU Engine(*)\Running Time' -ErrorAction Stop
    $rs = @($rt.CounterSamples)
    $rnz = @($rs | Where-Object { $_.CookedValue -gt 0 })
    Say ("Running Time 样本 {0} 个，非零 {1} 个" -f $rs.Count, $rnz.Count)
    if ($rnz.Count -gt 0) {
        $rnz | Sort-Object CookedValue -Descending | Select-Object -First 10 | ForEach-Object {
            Say ("   {0,-70} {1,10:N0}" -f $_.InstanceName, $_.CookedValue)
        }
    }
} catch { Say ("取不到 Running Time: " + $_.Exception.Message) }

try {
    $ad = Get-Counter -Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction Stop
    @($ad.CounterSamples) | ForEach-Object {
        Say ("   显存占用 {0,-50} {1,10:N0} B ({2:N1} MB)" -f $_.InstanceName, $_.CookedValue, ($_.CookedValue / 1MB))
    }
} catch { Say ("取不到 Adapter Memory: " + $_.Exception.Message) }

Say ''
Say '========== D. LUID -> 适配器 对照 =========='
$lk = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\WinSAT'
try {
    $eng = Get-Counter -Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction SilentlyContinue
    $luids = @($eng.CounterSamples | ForEach-Object {
        if ($_.InstanceName -match 'luid_0x([0-9A-Fa-f]{8})_0x([0-9A-Fa-f]{8})') { $Matches[1] + '_' + $Matches[2] }
    } | Sort-Object -Unique)
    Say ("出现的 LUID: " + ($luids -join ' , '))
} catch {}
Say ("适配器计数(注册表 Control\Video):")
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Video' -ErrorAction SilentlyContinue | ForEach-Object {
    $k = $_
    $sub = Get-ChildItem $k.PSPath -ErrorAction SilentlyContinue
    if ($sub) { Say ("   " + $k.PSChildName + "  子键 " + $sub.Count + " 个") }
}

Say ''
Say '========== E. PX 应用配置（最可靠判据）=========='
$paths = @(
    'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0',
    'HKLM:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0'
)
foreach ($base in $paths) {
    if (Test-Path $base) {
        Say ("--- " + $base)
        foreach ($name in @('ProfiledAppList', 'ProfilelessAppList')) {
            $p = Join-Path $base $name
            if (Test-Path $p) {
                $items = Get-ChildItem $p -ErrorAction SilentlyContinue
                Say ("    [{0}] 共 {1} 项" -f $name, $items.Count)
                foreach ($it in $items) {
                    $fp = (Get-ItemProperty $it.PSPath -ErrorAction SilentlyContinue).Filepath
                    $ts = (Get-ItemProperty $it.PSPath -ErrorAction SilentlyContinue).Timestamp
                    $extra = (Get-Item $it.PSPath).GetValueNames() -join '|'
                    Say ("      {0,-22} {1}" -f $it.PSChildName, $fp)
                    Say ("        Timestamp={0}  值名={1}" -f $ts, $extra)
                }
            } else {
                Say ("    [{0}] 不存在" -f $name)
            }
        }
        # 有没有别的子键提到 msedge
        $hit = Get-ChildItem $base -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match 'msedge' }
        if ($hit) { Say ("    ★ 提到 msedge 的子键: " + (($hit | ForEach-Object { $_.PSChildName }) -join ',')) }
        else { Say '    ★ 整个 PX 配置里没有出现 msedge' }
    } else {
        Say ("--- " + $base + "  不存在")
    }
}

Say ''
Say '========== F. Windows 图形首选项（用户手动指定过的应用）=========='
$ug = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
if (Test-Path $ug) {
    Get-Item $ug | Select-Object -ExpandProperty Property | ForEach-Object {
        Say ("   {0} = {1}" -f $_, (Get-ItemProperty $ug -Name $_).$_)
    }
} else { Say '   UserGpuPreferences 不存在（从没用过系统的"图形设置"）' }

Say ''
Say '========== G. 设备状态 =========='
Get-PnpDevice -Class Display -ErrorAction SilentlyContinue | ForEach-Object {
    Say ("   {0,-60} {1,-8} {2}" -f $_.FriendlyName, $_.Status, $_.InstanceId)
}
Say '   --- 内屏监视器与其父设备 ---'
Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | ForEach-Object {
    $par = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName 'DEVPKEY_Device_Parent' -ErrorAction SilentlyContinue).Data
    Say ("   {0}  父={1}  状态={2}" -f $_.InstanceId, $par, $_.Status)
}
if (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Enum\ROOT\BasicDisplay') {
    $bd = Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Enum\ROOT\BasicDisplay' -ErrorAction SilentlyContinue
    Say ("   ROOT\BasicDisplay 子项: " + (($bd | ForEach-Object { $_.PSChildName }) -join ','))
} else { Say '   ROOT\BasicDisplay 不存在' }

Say ''
Say '========== H. 驱动服务状态 =========='
foreach ($s in @('amdkmdap', 'amdkmdag', 'igfx', 'AMD External Events Utility', 'amdkmdag')) {
    $o = & sc.exe query $s 2>$null
    if ($o) {
        $st = ($o | Select-String 'STATE' | Select-Object -First 1).ToString().Trim()
        Say ("   {0,-28} {1}" -f $s, $st)
    } else {
        Say ("   {0,-28} 查不到" -f $s)
    }
}

Say ''
Say '========== I. 结论所需关键数字 =========='
Say ("   Edge 进程数: " + $edge.Count)
$px = 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0'
if (Test-Path $px) {
    $n1 = @(Get-ChildItem (Join-Path $px 'ProfiledAppList') -ErrorAction SilentlyContinue).Count
    $n2 = @(Get-ChildItem (Join-Path $px 'ProfilelessAppList') -ErrorAction SilentlyContinue).Count
    Say ("   PX ProfiledAppList 项数 = {0}   ProfilelessAppList 项数 = {1}" -f $n1, $n2)
}
Say '========== 完 =========='
