# _gpu_fix_preflight.ps1 —— 远程重绑核显驱动之前的飞行前检查（只读，不改任何东西）
# 目的：确认 ① 我的 SSH 走有线还是无线（决定能不能动无线驱动）
#            ② 能绑定这块核显的驱动包是否还在（不在就重绑不了）
#            ③ 改前快照 + 精确 InstanceId + 回滚预案

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$OUTDIR = 'C:\更新改造\win10-tune\_reports'
if (-not (Test-Path $OUTDIR)) { New-Item -ItemType Directory -Path $OUTDIR -Force | Out-Null }
$OUT = Join-Path $OUTDIR 'gpu_preflight.txt'

$lines = New-Object System.Collections.ArrayList
function Emit([string]$s = '') { [void]$lines.Add([string]$s); Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'

Head '0. 环境'
Emit ('主机名   : ' + $env:COMPUTERNAME)
Emit ('当前时间 : ' + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Emit ('管理员   : ' + (New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole('Administrator'))

Head '1. ★ 我的 SSH 走哪个网卡（决定能不能动无线驱动）'
$ip = '10.50.73.217'
try {
    $na = Get-NetIPAddress -IPAddress $ip -ErrorAction Stop
    Emit ('IP ' + $ip + ' 在接口 : ' + $na.InterfaceAlias + '   (ifIndex=' + $na.InterfaceIndex + ')')
    $ad = Get-NetAdapter -InterfaceIndex $na.InterfaceIndex -ErrorAction SilentlyContinue
    if ($ad) {
        Emit ('  网卡名称 : ' + $ad.Name)
        Emit ('  描述     : ' + $ad.InterfaceDescription)
        Emit ('  媒体类型 : ' + $ad.MediaType)
        Emit ('  物理介质 : ' + $ad.PhysicalMediaType)
        Emit ('  链路速度 : ' + $ad.LinkSpeed)
    }
} catch { Emit ('!! 查不到: ' + $_.Exception.Message) }

Sub '所有处于 Up 状态的网卡'
Get-NetAdapter -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'Up' } | ForEach-Object {
    Emit ('  [' + $_.Name + '] ' + $_.InterfaceDescription + ' | ' + $_.MediaType + ' | ' + $_.PhysicalMediaType + ' | ' + $_.LinkSpeed)
}

Head '2. 能绑定这块核显的驱动包还在不在（重绑的前提）'
Sub '哪些 oem*.inf 里含 DEV_0116'
$hit = Select-String -Path 'C:\Windows\INF\oem*.inf' -Pattern 'DEV_0116' -SimpleMatch -ErrorAction SilentlyContinue
if ($hit) {
    $hit | Group-Object Filename | ForEach-Object {
        Emit ('  ★ ' + $_.Name + '   命中 ' + $_.Count + ' 行')
    }
} else {
    Emit '  !! 没有任何 oem*.inf 含 DEV_0116 —— 重绑会失败，先别动'
}

Sub 'oem5.inf / oem4.inf 是否还在'
foreach ($f in 'oem4.inf', 'oem5.inf', 'oem6.inf') {
    $p = Join-Path 'C:\Windows\INF' $f
    if (Test-Path $p) {
        $fi = Get-Item $p
        Emit ('  ' + $f + '  存在  ' + $fi.Length + ' B   ' + $fi.LastWriteTime)
    } else {
        Emit ('  ' + $f + '  !! 不存在')
    }
}

Sub 'DriverStore\FileRepository 里的显示相关驱动包'
Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match 'igd|kit|amd|ati|catalyst|basic' } |
    Sort-Object Name | ForEach-Object {
        Emit ('  ' + $_.Name + '   ' + $_.LastWriteTime)
    }

Sub 'igfx 服务的驱动文件是否在位'
$igfxPath = 'C:\Windows\System32\drivers\igdkmd64.sys'
if (Test-Path $igfxPath) {
    $fi = Get-Item $igfxPath
    Emit ('  igdkmd64.sys  存在  ' + [math]::Round($fi.Length / 1MB, 2) + ' MB   ' + $fi.LastWriteTime)
} else {
    Emit '  !! igdkmd64.sys 不存在'
}

Head '3. 改前快照：当前绑定状态'
Sub ('Enum 键：' + $INTEL_INST)
$k1 = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST
if (Test-Path $k1) {
    $p1 = Get-ItemProperty $k1
    foreach ($n in 'Service', 'Driver', 'ClassGUID', 'ConfigFlags', 'DeviceDesc', 'Mfg', 'Capabilities') {
        Emit ('  ' + $n.PadRight(14) + ' = ' + $p1.$n)
    }
} else { Emit '  !! 键不存在' }

Sub 'AMD 独显的 Enum 键'
$AMD_INST = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189a9b7f&0&0008'
$k2 = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $AMD_INST
if (Test-Path $k2) {
    $p2 = Get-ItemProperty $k2
    foreach ($n in 'Service', 'Driver', 'ConfigFlags') {
        Emit ('  ' + $n.PadRight(14) + ' = ' + $p2.$n)
    }
} else { Emit '  !! 键不存在' }

Sub 'Control\Class\{4d36e968...} 的 \0000 ~ \0003'
foreach ($i in '0000', '0001', '0002', '0003') {
    $ck = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\' + $i
    if (Test-Path $ck) {
        $cp = Get-ItemProperty $ck -ErrorAction SilentlyContinue
        Emit ('  \' + $i + '  InfPath=' + $cp.InfPath + '  MatchingDeviceId=' + $cp.MatchingDeviceId)
        Emit ('        Provider=' + $cp.ProviderName)
        Emit ('        InstalledDisplayDrivers=' + $cp.InstalledDisplayDrivers)
    }
}

Head '4. 显示类设备清单 + 精确 InstanceId'
Get-PnpDevice -Class Display -ErrorAction SilentlyContinue | ForEach-Object {
    Emit ('  [' + $_.Status + '] ' + $_.FriendlyName)
    Emit ('        ' + $_.InstanceId)
}
Sub '监视器类设备'
Get-PnpDevice -Class Monitor -ErrorAction SilentlyContinue | ForEach-Object {
    Emit ('  [' + $_.Status + '] ' + $_.FriendlyName + '   ' + $_.InstanceId)
}
Sub 'Win32_VideoController 现状'
Get-CimInstance Win32_VideoController -ErrorAction SilentlyContinue | ForEach-Object {
    Emit ('  名称   : ' + $_.Name)
    Emit ('  驱动版本: ' + $_.DriverVersion + '   日期: ' + $_.DriverDate)
    Emit ('  InstalledDisplayDrivers: ' + $_.InstalledDisplayDrivers)
    Emit ''
}

Head '5. 相关服务状态'
foreach ($n in 'igfx', 'amdkmdap', 'amdkmdag', 'monitor', 'BasicDisplay', 'BasicRender') {
    $svc = Get-Service -Name $n -ErrorAction SilentlyContinue
    if ($svc) {
        $reg = 'HKLM:\SYSTEM\CurrentControlSet\Services\' + $n
        $st = (Get-ItemProperty $reg -ErrorAction SilentlyContinue).Start
        Emit ('  ' + $n.PadRight(14) + ' ' + $svc.Status.ToString().PadRight(9) + ' Start=' + $st + '   ImagePath=' + $svc.DisplayName)
    } else {
        Emit ('  ' + $n.PadRight(14) + ' 服务不存在')
    }
}

Head '6. 系统还原可用性（回滚兜底）'
$vss = Get-Service VSS -ErrorAction SilentlyContinue
Emit ('  VSS 服务 : ' + $vss.Status + ' / ' + $vss.StartType)
$srKey = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore'
if (Test-Path $srKey) {
    $sr = Get-ItemProperty $srKey -ErrorAction SilentlyContinue
    Emit ('  DisableSR            = ' + $sr.DisableSR)
    Emit ('  RPSessionInterval    = ' + $sr.RPSessionInterval)
    Emit ('  SystemRestorePointCreationFrequency = ' + $sr.SystemRestorePointCreationFrequency)
} else { Emit '  无 SystemRestore 注册表键' }
try {
    $rp = Get-ComputerRestorePoint -ErrorAction Stop
    Emit ('  已有还原点数量: ' + @($rp).Count)
    @($rp) | Select-Object -Last 3 | ForEach-Object {
        Emit ('    ' + $_.CreationTime + '  ' + $_.Description)
    }
} catch { Emit ('  读还原点失败: ' + $_.Exception.Message) }

Head '7. 改前基线：最近一次开机的 Session1InitDuration'
try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 3 -ErrorAction Stop
    foreach ($e in $ev) {
        [xml]$x = $e.ToXml()
        $d = @{}
        foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
        Emit ('  ' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') +
              '  BootTime=' + $d['BootTime'] +
              '  SmssInit=' + $d['BootSmssInitTime'] +
              '  S1Init=' + $d['Session1InitDuration'])
    }
} catch { Emit ('  读取失败: ' + $_.Exception.Message) }

Head '完成'
Emit ('输出已存: ' + $OUT)

$lines | Out-File -FilePath $OUT -Encoding UTF8
