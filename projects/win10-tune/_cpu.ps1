<#
  现在到底谁在吃 CPU —— 按累计 CPU 时间排序
  顺便看看有没有 P2P 共享带宽类的进程在跑
#>
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

Write-Output '=== 按累计 CPU 时间排序（前 15）==='
Get-Process -ErrorAction SilentlyContinue |
    Sort-Object CPU -Descending | Select-Object -First 15 | ForEach-Object {
        $c = 0.0
        if ($_.CPU) { $c = [math]::Round($_.CPU, 1) }
        Write-Output ("  {0,-28} PID={1,-7} CPU累计={2,9} 秒  内存={3,7:N0} MB" -f `
            $_.ProcessName, $_.Id, $c, ($_.WorkingSet64 / 1MB))
    }

Write-Output ''
Write-Output '=== 按内存排序（前 10）==='
Get-Process -ErrorAction SilentlyContinue |
    Sort-Object WorkingSet64 -Descending | Select-Object -First 10 | ForEach-Object {
        Write-Output ("  {0,-28} PID={1,-7} 内存={2,7:N0} MB" -f $_.ProcessName, $_.Id, ($_.WorkingSet64 / 1MB))
    }

Write-Output ''
Write-Output '=== 进程数量 / 系统负载 ==='
$p = @(Get-Process -ErrorAction SilentlyContinue)
Write-Output ("  进程总数: {0}" -f $p.Count)
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
Write-Output ("  CPU 当前负载: {0}%" -f $cpu.LoadPercentage)
$os = Get-CimInstance Win32_OperatingSystem
Write-Output ("  可用内存: {0:N2} GB / 共 {1:N2} GB" -f ($os.FreePhysicalMemory/1MB), ($os.TotalVisibleMemorySize/1MB))

Write-Output ''
Write-Output '=== 重点怀疑对象：P2P 共享带宽 / 加速器 / 代理类进程 ==='
Get-Process -ErrorAction SilentlyContinue |
    Where-Object { $_.ProcessName -match 'gulu|supervisor|OneThing|biubiu|accel|proxy|Watt|Steam\+\+|clash|v2ray|xray|netch|cloudmusic|steam' } |
    ForEach-Object {
        $c = 0.0
        if ($_.CPU) { $c = [math]::Round($_.CPU, 1) }
        Write-Output ("  {0,-26} PID={1,-7} CPU累计={2,9} 秒  内存={3,7:N0} MB  启动={4}" -f `
            $_.ProcessName, $_.Id, $c, ($_.WorkingSet64/1MB), $_.StartTime)
    }

Write-Output ''
Write-Output '=== 这些程序占用了多少 CPU（累计秒 / 开机时长）==='
$up = ((Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime).TotalSeconds
Write-Output ("  开机已 {0:N0} 秒" -f $up)
Get-Process -ErrorAction SilentlyContinue |
    Where-Object { $_.ProcessName -match 'gulu|supervisor|OneThing|biubiu|accel' } |
    ForEach-Object {
        if ($_.CPU) {
            Write-Output ("  {0,-26} 占单核 {1:N1}% 的时间" -f $_.ProcessName, (100 * $_.CPU / $up))
        }
    }

Write-Output ''
Write-Output '===== 结束 ====='
