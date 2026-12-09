# _px_dump.ps1 -- 只读：把 PowerXpress 配置整个摊开，找"高性能/省电"到底存在哪
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

Say '===== 1. 现在 PX 列表的每一条明细（含时间戳和所有值名）====='
$px = 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0'
foreach ($name in @('ProfiledAppList', 'ProfilelessAppList')) {
    $p = Join-Path $px $name
    if (Test-Path $p) {
        Say ('--- ' + $name)
        foreach ($it in @(Get-ChildItem $p -ErrorAction SilentlyContinue)) {
            $ip = Get-ItemProperty $it.PSPath
            Say ('   [' + $it.PSChildName + ']  ' + $ip.Filepath)
            Say ('        Timestamp = ' + $ip.Timestamp + '   值名 = ' + (($it.GetValueNames()) -join '|'))
        }
    }
}

Say ''
Say '===== 2. PX 整棵树全量转储 ====='
function DumpKey($path, $indent) {
    if (-not (Test-Path $path)) { Say ($indent + '<不存在> ' + $path); return }
    $item = Get-Item $path
    $names = @($item.GetValueNames())
    if ($names.Count -gt 0 -or $indent.Length -le 6) {
        Say ($indent + '[' + $item.PSChildName + ']')
        foreach ($vn in $names) {
            $v = $item.GetValue($vn)
            if ($v -is [byte[]]) { $v = '[' + $v.Length + ' 字节]' }
            Say ($indent + '   ' + $vn + ' = ' + $v)
        }
    }
    foreach ($sk in @(Get-ChildItem $path -ErrorAction SilentlyContinue)) {
        DumpKey $sk.PSPath ($indent + '  ')
    }
}
DumpKey 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress' '  '

Say ''
Say '===== 3. 整个 HKCU\Software\ATI 里提到 cloudmusic 的地方 ====='
$found = 0
Get-ChildItem 'HKCU:\Software\ATI' -Recurse -ErrorAction SilentlyContinue | ForEach-Object {
    $k = $_
    $names = @($k.GetValueNames())
    if ($names.Count -eq 0) { return }
    $vals = @()
    foreach ($n in $names) { $vals += ('' + $k.GetValue($n)) }
    if (($vals -join '|') -match 'cloudmusic') {
        $found++
        Say ('   ★ ' + $k.Name)
        foreach ($n in $names) {
            $v = $k.GetValue($n)
            if ($v -is [byte[]]) { $v = '[' + $v.Length + ' 字节]' }
            Say ('        ' + $n + ' = ' + $v)
        }
    }
}
Say ('   命中 ' + $found + ' 处')

Say ''
Say '===== 4. ★ GPU 引擎里出现的所有进程（不只看非零）====='
$rt = Get-Counter -Counter '\GPU Engine(*)\Running Time' -ErrorAction SilentlyContinue
if ($rt) {
    $seen = @{}
    foreach ($s in $rt.CounterSamples) {
        if ($s.InstanceName -match 'pid_(\d+)_') {
            $p2 = [int]$Matches[1]
            if (-not $seen.ContainsKey($p2)) {
                $pn = '?'
                $pr = Get-Process -Id $p2 -ErrorAction SilentlyContinue
                if ($pr) { $pn = $pr.ProcessName }
                $seen[$p2] = @{ Name = $pn; Cnt = 0; Max = 0.0 }
            }
            $seen[$p2].Cnt++
            if ($s.CookedValue -gt $seen[$p2].Max) { $seen[$p2].Max = $s.CookedValue }
        }
    }
    Say '   PID    进程名                 引擎样本数   最大 Running Time'
    foreach ($k2 in ($seen.Keys | Sort-Object)) {
        Say ("   {0,-6} {1,-24} {2,-12} {3:N0}" -f $k2, $seen[$k2].Name, $seen[$k2].Cnt, $seen[$k2].Max)
    }
    Say '   （Running Time 全为 0 = 该进程只是"登记"在 GPU 上，还没真正渲染过）'
}

Say ''
Say '===== 5. 有几个逻辑适配器 / 显存占用 ====='
$ad = Get-Counter -Counter '\GPU Adapter Memory(*)\Dedicated Usage' -ErrorAction SilentlyContinue
if ($ad) {
    Say ("   适配器内存实例数 = " + @($ad.CounterSamples).Count)
    foreach ($s in $ad.CounterSamples) { Say ("   {0,-56} {1,10:N0} B" -f $s.InstanceName, $s.CookedValue) }
}

Say ''
Say '===== 6. CCC 配置/日志文件 ====='
foreach ($d in @(([Environment]::GetFolderPath('LocalApplicationData') + '\ATI'),
                 ([Environment]::GetFolderPath('ApplicationData') + '\ATI'),
                 'C:\ProgramData\ATI')) {
    if (Test-Path $d) {
        Say ('   有 ' + $d)
        Get-ChildItem $d -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 30 | ForEach-Object {
            Say ('      ' + $_.FullName + '   ' + $_.Length + ' B   ' + $_.LastWriteTime)
        }
    } else { Say ('   没有 ' + $d) }
}
Say '########## 完 ##########'
