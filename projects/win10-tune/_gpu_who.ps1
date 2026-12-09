# _gpu_who.ps1 -- 只读：现在到底谁在碰 GPU？独显被唤醒了吗？
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

Say '===== 1. 网易云音乐相关进程 ====='
$mus = @(Get-Process | Where-Object { $_.ProcessName -match 'cloudmusic|netease|music' })
if ($mus.Count -gt 0) {
    foreach ($m in $mus) {
        Say ("   {0,-26} PID={1,-6} Session={2}  内存={3,7:N0} MB" -f $m.ProcessName, $m.Id, $m.SessionId, ($m.WorkingSet64 / 1MB))
    }
} else { Say '   没找到名字含 music / netease 的进程' }

Say ''
Say '===== 2. 会话 1 里当前开着的窗口程序（前 25 个，按内存）====='
Get-Process | Where-Object { $_.SessionId -eq 1 -and $_.MainWindowTitle } |
    Sort-Object -Property WorkingSet64 -Descending | Select-Object -First 25 | ForEach-Object {
        $t = $_.MainWindowTitle
        if ($t.Length -gt 40) { $t = $t.Substring(0, 40) + '...' }
        Say ("   {0,-26} PID={1,-6} {2,7:N0} MB   {3}" -f $_.ProcessName, $_.Id, ($_.WorkingSet64 / 1MB), $t)
    }

Say ''
Say '===== 3. ★ GPU 引擎 Running Time —— 谁真的碰过 GPU ====='
Say '   （本机 Utilization Percentage 恒 0 不可用，Running Time 可用；单位 100ns）'
$rt = Get-Counter -Counter '\GPU Engine(*)\Running Time' -ErrorAction SilentlyContinue
if ($rt) {
    $rows = @()
    foreach ($s in $rt.CounterSamples) {
        if ($s.InstanceName -match 'pid_(\d+)_.*luid_0x([0-9A-Fa-f]{8})_0x([0-9A-Fa-f]{8}).*engtype_(\w+)') {
            $p2 = [int]$Matches[1]
            $lu = $Matches[2] + '_' + $Matches[3]
            $en = $Matches[4]
            $pn = '?'
            $pr = Get-Process -Id $p2 -ErrorAction SilentlyContinue
            if ($pr) { $pn = $pr.ProcessName }
            $rows += New-Object psobject -Property @{ PID = $p2; Name = $pn; LUID = $lu; Engine = $en; RT = $s.CookedValue }
        }
    }
    Say ("   样本总数 = {0}" -f $rt.CounterSamples.Count)
    $nz = @($rows | Where-Object { $_.RT -gt 0 })
    Say ("   非零的 = {0} 条" -f $nz.Count)
    if ($nz.Count -gt 0) {
        $nz | Sort-Object -Property RT -Descending | Select-Object -First 25 | ForEach-Object {
            Say ("      {0,-24} PID={1,-6} LUID={2} eng={3,-10} 累计={4:N0}" -f $_.Name, $_.PID, $_.LUID, $_.Engine, $_.RT)
        }
    }
    Say '   --- 出现的 LUID 汇总（有几个逻辑适配器）---'
    $rows | Group-Object -Property LUID | ForEach-Object {
        $pids = (($_.Group | Select-Object -ExpandProperty PID -Unique) -join ',')
        Say ("      LUID {0} ： {1} 条样本，涉及 PID = {2}" -f $_.Name, $_.Count, $pids)
    }
} else { Say '   取不到 GPU Engine 计数器' }

Say ''
Say '===== 4. 显存占用（判断活动适配器是谁）====='
$ad = Get-Counter -Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
if ($ad) {
    foreach ($s in $ad.CounterSamples) {
        Say ("   {0,-56} {1,10:N0} B  ({2:N1} MB)" -f $s.InstanceName, $s.CookedValue, ($s.CookedValue / 1MB))
    }
} else { Say '   取不到 Adapter Memory' }

Say ''
Say '===== 5. ★ PX 应用配置 —— 有没有程序被指定用独显 ====='
$px = 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0'
if (Test-Path $px) {
    foreach ($name in @('ProfiledAppList', 'ProfilelessAppList')) {
        $p = Join-Path $px $name
        if (Test-Path $p) {
            $items = @(Get-ChildItem $p -ErrorAction SilentlyContinue)
            Say ("   [{0}] 共 {1} 项：" -f $name, $items.Count)
            foreach ($it in $items) {
                $fp = (Get-ItemProperty $it.PSPath -ErrorAction SilentlyContinue).Filepath
                Say ("      " + $fp)
            }
        }
    }
    $hit = @(Get-ChildItem $px -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match 'music|netease|msedge' })
    if ($hit.Count -gt 0) { Say ("   ★ 提到 music/netease/msedge 的子键：" + (($hit | ForEach-Object { $_.PSChildName }) -join ',')) }
    else { Say '   ★ 整个 PX 配置里没有 music / netease / msedge' }
} else { Say '   PX 配置键不存在' }

Say ''
Say '===== 6. 两张卡的当前状态 ====='
Get-PnpDevice -Class Display -ErrorAction SilentlyContinue | ForEach-Object {
    Say ("   {0,-44} {1,-8} {2}" -f $_.FriendlyName, $_.Status, $_.InstanceId)
}
foreach ($sv in @('amdkmdap', 'amdkmdag', 'igfx')) {
    $o = & sc.exe query $sv 2>$null
    if ($o) {
        $st = ($o | Select-String 'STATE' | Select-Object -First 1).ToString().Trim()
        Say ("   {0,-16} {1}" -f $sv, $st)
    }
}

Say ''
Say '===== 7. 一句话汇总 ====='
Say ("   会话 1 窗口程序数 = " + @(Get-Process | Where-Object { $_.SessionId -eq 1 -and $_.MainWindowTitle }).Count)
Say '########## 完 ##########'
