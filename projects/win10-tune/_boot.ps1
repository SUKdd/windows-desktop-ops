<#
=====================================================================
  开机耗时归因 —— 找出到底是哪一步慢
=====================================================================
  只读。读取 Microsoft-Windows-Diagnostics-Performance/Operational：
    ID 100 = 总开机耗时
    ID 101 = 启动应用慢
    ID 102 = 驱动初始化慢
    ID 103 = 服务启动慢
    ID 106 = 后台服务慢
    ID 109 = 设备初始化慢
    ID 110 = 会话初始化慢
=====================================================================
#>

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$log = 'Microsoft-Windows-Diagnostics-Performance/Operational'

try {
    $ev = @(Get-WinEvent -LogName $log -MaxEvents 500 -ErrorAction Stop)
} catch {
    Write-Output ("读不到该日志: {0}" -f $_.Exception.Message)
    exit 1
}

Write-Output ("日志事件总数: {0}" -f $ev.Count)

$boots = @($ev | Where-Object { $_.Id -eq 100 } | Select-Object -First 3)
Write-Output ("找到 {0} 次开机记录" -f $boots.Count)

$i = 0
foreach ($b in $boots) {
    $i++
    $x = [xml]$b.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }

    Write-Output ''
    Write-Output ('=' * 66)
    Write-Output ("第 {0} 次开机: {1}" -f $i, $b.TimeCreated)
    Write-Output ('=' * 66)

    Write-Output '  [各阶段耗时 / 毫秒]'
    foreach ($k in $d.Keys) {
        if ($k -match 'Time$|Duration') {
            $v = 0.0
            [void][double]::TryParse($d[$k], [ref]$v)
            if ($v -gt 0) { Write-Output ("    {0,-38} {1,10:N0}" -f $k, $v) }
        }
    }

    # 这次开机之后 6 分钟内的"慢XX"事件
    $start = $b.TimeCreated
    $end = $start.AddMinutes(6)
    $sub = @($ev | Where-Object { $_.TimeCreated -ge $start -and $_.TimeCreated -le $end -and $_.Id -ne 100 })

    if ($sub.Count -eq 0) {
        Write-Output '  （该时间窗内没有其它慢事件记录）'
        continue
    }

    Write-Output ''
    Write-Output ("  [启动过程中拖后腿的项，共 {0} 条]" -f $sub.Count)
    Write-Output ("    {0,-5} {1,-44} {2,10}" -f 'ID', '名称', '耗时(ms)')
    Write-Output ('    ' + ('-' * 62))

    foreach ($e in ($sub | Sort-Object TimeCreated)) {
        $xx = [xml]$e.ToXml()
        $nm = ''
        $dur = 0.0
        foreach ($n in $xx.Event.EventData.Data) {
            if ($n.Name -match 'Name|FriendlyName|FileName|Service|Device') {
                if (-not $nm) { $nm = $n.'#text' }
            }
            if ($n.Name -match 'Time|Duration') {
                $v2 = 0.0
                [void][double]::TryParse($n.'#text', [ref]$v2)
                if ($v2 -gt $dur) { $dur = $v2 }
            }
        }
        if ($nm.Length -gt 43) { $nm = $nm.Substring(0, 43) }
        Write-Output ("    {0,-5} {1,-44} {2,10:N0}" -f $e.Id, $nm, $dur)
    }
}

Write-Output ''
Write-Output '===== 归因结束 ====='
