<#
=====================================================================
  第三轮探针 —— 只读，为了做优化决策
=====================================================================
  * SSD 真实健康度 / 延迟 / 接口速率（排除硬盘本身有病）
  * 引导启动驱动列表（找 dam 和可疑的残留过滤驱动）
  * 第三方自动启动服务
  * 那个 ShareMouse 服务到底指向什么
  * 显卡（确认 StartCCC 是不是孤儿）
  * 是否装了打印机（决定 Spooler 能不能关）
  * 启动项是否被"已禁用"（StartupApproved）
=====================================================================
#>

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}
function Sec { param([string]$t) Write-Output ''; Write-Output ('=' * 66); Write-Output "  $t"; Write-Output ('=' * 66) }

Sec 'SSD 健康度 / 可靠性计数器'
try {
    Get-PhysicalDisk | ForEach-Object {
        $d = $_
        Write-Output ("  {0}  {1}  {2:N1} GB  健康={3}  运行状态={4}" -f $d.FriendlyName, $d.MediaType, ($d.Size/1GB), $d.HealthStatus, $d.OperationalStatus)
        Write-Output ("    总线={0}  固件={1}  序列号={2}" -f $d.BusType, $d.FirmwareVersion, $d.SerialNumber)
        try {
            $rc = $d | Get-StorageReliabilityCounter -ErrorAction Stop
            Write-Output ("    温度={0}C  通电小时={1}  读错误={2}  写错误={3}  磨损={4}" -f `
                $rc.Temperature, $rc.PowerOnHours, $rc.ReadErrorsTotal, $rc.WriteErrorsTotal, $rc.Wear)
        } catch { Write-Output ("    可靠性计数器不可用: {0}" -f $_.Exception.Message) }
    }
    Write-Output ''
    Get-Disk | ForEach-Object {
        Write-Output ("  磁盘{0}: 分区表={1} 总线={2} 健康={3}" -f $_.Number, $_.PartitionStyle, $_.BusType, $_.HealthStatus)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '引导启动 / 系统启动 驱动（按 StartMode）'
try {
    $drv = @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue)
    foreach ($mode in @('Boot','System')) {
        $list = @($drv | Where-Object { $_.StartMode -eq $mode })
        Write-Output ("  [{0}] 共 {1} 个" -f $mode, $list.Count)
        $list | ForEach-Object { Write-Output ("     {0,-26} 状态={1}" -f $_.Name, $_.State) }
    }
    Write-Output ''
    Write-Output '  重点看 dam / 以及任何第三方过滤驱动:'
    $drv | Where-Object { $_.Name -match 'dam|avg|avast|kav|eset|360|qq|tencent|symc|mfe|tm|filter|mouse' } | ForEach-Object {
        Write-Output ("     {0,-26} 启动={1,-9} 状态={2,-9} 路径={3}" -f $_.Name, $_.StartMode, $_.State, $_.PathName)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '第三方"自动"服务（非微软）'
try {
    $svcs = @(Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
              Where-Object { $_.StartMode -eq 'Auto' -and $_.PathName -and ($_.PathName -notmatch 'C:\\Windows\\system32|C:\\Windows\\System32') })
    Write-Output ("  共 {0} 个" -f $svcs.Count)
    $svcs | Sort-Object Name | ForEach-Object {
        Write-Output ("     {0,-28} {1,-9} {2}" -f $_.Name, $_.State, ($_.PathName -replace '^"','' -replace '"$',''))
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec 'ShareMouse 服务详情（启动失败的那个）'
try {
    $s = Get-CimInstance Win32_Service -Filter "Name='ShareMouse'" -ErrorAction SilentlyContinue
    if ($s) {
        Write-Output ("  名称={0}  显示名={1}" -f $s.Name, $s.DisplayName)
        Write-Output ("  路径={0}" -f $s.PathName)
        Write-Output ("  启动模式={0}  状态={1}  退出码={2}" -f $s.StartMode, $s.State, $s.ExitCode)
        $exe = ($s.PathName -replace '^"','' -replace '"$','' -replace ' -.*$','')
        Write-Output ("  该文件是否存在: {0}" -f (Test-Path $exe))
    } else { Write-Output '  没有这个服务' }
    Write-Output ''
    Write-Output '  所有"路径指向不存在的文件"的服务:'
    $bad = @(Get-CimInstance Win32_Service -ErrorAction SilentlyContinue | Where-Object {
        $_.PathName -and ($_.PathName -match '^"?([A-Za-z]:\\[^"]+\.exe)') -and (-not (Test-Path $Matches[1]))
    })
    if ($bad.Count -eq 0) { Write-Output '     （没有）' }
    foreach ($b in $bad) {
        Write-Output ("     {0,-26} 启动={1,-9} 路径={2}" -f $b.Name, $b.StartMode, $b.PathName)
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '显卡 / 是否装了打印机'
try {
    Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | ForEach-Object {
        Write-Output ("  显卡: {0}   驱动 {1}" -f $_.Name, $_.DriverVersion)
    }
    Write-Output ''
    $pr = @(Get-CimInstance Win32_Printer -ErrorAction SilentlyContinue)
    Write-Output ("  打印机 {0} 台" -f $pr.Count)
    $pr | ForEach-Object { Write-Output ("     {0}  默认={1}" -f $_.Name, $_.Default) }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '启动项是否已被禁用（StartupApproved）'
try {
    foreach ($p in @('HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run',
                     'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run')) {
        if (Test-Path $p) {
            Write-Output ("  [{0}]" -f $p)
            $k = Get-ItemProperty $p -ErrorAction SilentlyContinue
            $k.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
                $v = $_.Value
                $state = '启用'
                if ($v -is [byte[]] -and $v.Length -gt 0) {
                    if ($v[0] -band 1) { $state = '禁用' }
                }
                Write-Output ("     {0,-56} {1}" -f $_.Name, $state)
            }
        }
    }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '内存/页面文件 细节'
try {
    Write-Output ("  页面文件设置:")
    Get-CimInstance Win32_PageFileSetting -ErrorAction SilentlyContinue | ForEach-Object {
        Write-Output ("     {0}  初始={1} MB  最大={2} MB" -f $_.Name, $_.InitialSize, $_.MaximumSize)
    }
    $cs = Get-CimInstance Win32_ComputerSystem
    Write-Output ("  自动管理页面文件: {0}" -f $cs.AutomaticManagedPagefile)
    $os = Get-CimInstance Win32_OperatingSystem
    Write-Output ("  提交内存: 上限 {0:N1} GB / 已用 {1:N1} GB" -f ($os.TotalVirtualMemorySize/1MB), (($os.TotalVirtualMemorySize-$os.FreeVirtualMemory)/1MB))
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Write-Output ''
Write-Output '===== 第三轮结束 ====='
