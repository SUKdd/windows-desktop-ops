# 针对性复核（只读）：网络 / 字体 / 核显状态 / 校园网认证
$ErrorActionPreference = 'SilentlyContinue'

function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(16) + ': ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  针对性复核（只读）                          #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

# ---------------------------------------------------------------- A
Sec 'A. 开机与运行状态'
$os = Get-CimInstance Win32_OperatingSystem
KV '上次开机' $os.LastBootUpTime
KV '已运行' ([math]::Round(((Get-Date) - $os.LastBootUpTime).TotalMinutes, 1).ToString() + ' 分钟')
KV '可用内存' ([math]::Round($os.FreePhysicalMemory / 1MB, 2).ToString() + ' GB / ' + [math]::Round($os.TotalVisibleMemorySize / 1MB, 2) + ' GB')

# ---------------------------------------------------------------- B
Sec 'B. 核显 Intel HD 3000 到底什么状态'
$intel = Get-PnpDevice -InstanceId 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
if ($intel) {
    KV '状态' ($intel.Status + '   Problem=' + $intel.Problem + ' (' + $intel.ProblemDescription + ')')
    KV 'Class' $intel.Class
    KV 'FriendlyName' $intel.FriendlyName
}
Write-Host '  --- 该设备的 Service / Driver 绑定 ---'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Enum\PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
KV 'Service' (Get-ItemProperty -Path $k -Name 'Service').Service
KV 'Driver' (Get-ItemProperty -Path $k -Name 'Driver').Driver
KV 'ConfigFlags' (Get-ItemProperty -Path $k -Name 'ConfigFlags').ConfigFlags
Write-Host '  --- 该设备的子设备（显示输出挂在哪） ---'
Get-PnpDeviceProperty -InstanceId $intel.InstanceId -KeyName 'DEVPKEY_Device_Children' | ForEach-Object { KV '  child' $_.Data }
Write-Host '  --- 所有显示类设备 ---'
Get-PnpDevice -Class Display | ForEach-Object { KV ('  ' + $_.Status) ($_.FriendlyName + '   ' + $_.InstanceId) }
Write-Host '  --- 内屏挂在谁下面 ---'
$mon = Get-PnpDevice -Class Monitor | Select-Object -First 1
if ($mon) {
    KV '监视器' $mon.FriendlyName
    KV '  父设备' (Get-PnpDeviceProperty -InstanceId $mon.InstanceId -KeyName 'DEVPKEY_Device_Parent').Data
}
Write-Host '  --- keep_igfx 最近日志 ---'
Get-Content 'C:\更新改造\win10-tune\_logs\keep_igfx.log' -Tail 6 | ForEach-Object { Write-Host ('  ' + $_) }

# ---------------------------------------------------------------- C
Sec 'C. 网络：多种方法交叉验证'
KV 'DNS 服务器' ((Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object { $_.ServerAddresses } | Select-Object -First 1).ServerAddresses -join ', ')
Write-Host '  --- 网卡状态 ---'
Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | ForEach-Object {
    KV ('  ' + $_.Name) ($_.InterfaceDescription + '   ' + $_.LinkSpeed)
}
Write-Host '  --- IP ---'
Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' } | ForEach-Object {
    KV ('  ' + $_.InterfaceAlias) ($_.IPAddress + '/' + $_.PrefixLength)
}
Write-Host '  --- 原始 TCP 探测（每个 5 秒超时）---'
function TcpProbe($h, $p, $ms) {
    $c = New-Object System.Net.Sockets.TcpClient
    try {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $iar = $c.BeginConnect($h, $p, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne($ms, $false)) { $c.EndConnect($iar); $sw.Stop(); return ('通 (' + $sw.ElapsedMilliseconds + 'ms)') }
        return '不通(超时)'
    } catch { return ('不通: ' + $_.Exception.Message) } finally { try { $c.Close() } catch {} }
}
foreach ($t in @(@('110.242.70.57', 443), @('www.baidu.com', 443), @('14.215.177.38', 80), @('www.qq.com', 443), @('www.wps.cn', 443))) {
    KV ('  TCP ' + $t[0]) (TcpProbe $t[0] $t[1] 5000)
}
Write-Host '  --- HTTP 实测 ---'
try {
    $r = Invoke-WebRequest -Uri 'http://www.baidu.com' -TimeoutSec 12 -UseBasicParsing
    KV '  HTTP baidu' ('状态 ' + $r.StatusCode + '  长度 ' + $r.RawContentLength)
} catch { KV '  HTTP baidu' ('失败: ' + $_.Exception.Message) }
try {
    $r2 = Invoke-WebRequest -Uri 'http://connect.rom.miui.com/generate_204' -TimeoutSec 12 -UseBasicParsing
    KV '  HTTP 204探测' ('状态 ' + $r2.StatusCode)
} catch { KV '  HTTP 204探测' ('失败: ' + $_.Exception.Message) }
Write-Host '  --- 校园网认证客户端（Dr.COM 类）---'
$svc = Get-Service | Where-Object { $_.Name -match 'drcom|portal|netkeeper|srun|ruijie|eportal' }
if ($svc) { $svc | ForEach-Object { KV ('  服务 ' + $_.Name) ($_.Status.ToString() + '  ' + $_.DisplayName) } } else { Write-Host '  没找到常见校园网认证服务' }
$proc = Get-Process | Where-Object { $_.ProcessName -match 'drcom|portal|netkeeper|srun|ruijie|eportal|Supplicant' }
if ($proc) { $proc | ForEach-Object { KV ('  进程 ' + $_.ProcessName) ('PID ' + $_.Id) } } else { Write-Host '  没找到常见认证进程' }
Write-Host '  --- 代理/网关 ---'
KV '  默认网关' ((Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Select-Object -First 1).NextHop)

# ---------------------------------------------------------------- D
Sec 'D. 字体：注册表里的真实名字'
$freg = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
$names = @($freg.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { $_.Name })
KV '字体条目数' $names.Count
Write-Host '  --- 含中文名的 ---'
$cjk = @($names | Where-Object { $_ -match '[\u4e00-\u9fff]' })
KV '  中文名字体数' $cjk.Count
$cjk | Sort-Object | ForEach-Object { Write-Host ('    ' + $_) }
Write-Host '  --- 前 60 个（看命名规律）---'
$names | Sort-Object | Select-Object -First 60 | ForEach-Object { Write-Host ('    ' + $_) }
Write-Host '  --- 字体文件目录 ---'
$fd = Get-ChildItem 'C:\Windows\Fonts' -File
KV '  字体文件数' $fd.Count
KV '  占用' ([math]::Round(($fd | Measure-Object Length -Sum).Sum / 1MB, 1).ToString() + ' MB')

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  复核结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
