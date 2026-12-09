# _gpu_proof.ps1 -- 只读：把"独显到底活着到什么程度"的证据全部摊开
# 走直播台执行（会话 1）。不使用 Win32_VideoController（会卡死直播台）。
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

$amdId = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'
$intId = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'

Say '########## A. 设备状态与问题代码 ##########'
foreach ($pair in @(@('AMD 独显 Radeon HD 7400M', $amdId), @('Intel 核显 HD 3000', $intId))) {
    $nm = $pair[0]; $id = $pair[1]
    Say ("--- " + $nm)
    $d = Get-PnpDevice -InstanceId $id -ErrorAction SilentlyContinue
    if ($d) {
        Say ("   FriendlyName = " + $d.FriendlyName)
        Say ("   Status       = " + $d.Status + "    Class = " + $d.Class + "    Present = " + $d.Present)
    } else { Say '   !! 设备不存在' }
    foreach ($k in @('DEVPKEY_Device_ProblemCode', 'DEVPKEY_Device_ProblemStatus', 'DEVPKEY_Device_DevNodeStatus')) {
        $v = Get-PnpDeviceProperty -InstanceId $id -KeyName $k -ErrorAction SilentlyContinue
        if ($v) { Say ("   {0,-32} = {1}" -f $k, $v.Data) }
    }
}
Say ''
Say '--- pnputil 的视角 ---'
$o = & pnputil.exe /enum-devices /instanceid $amdId 2>&1
foreach ($l in $o) { Say ('   ' + $l) }

Say ''
Say '########## B. PCI 资源分配（总线有没有真的把地址分给它）##########'
$reg = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $amdId
Say ('   注册表键: ' + $reg)
if (Test-Path $reg) {
    $p = Get-ItemProperty $reg
    foreach ($n in @('ConfigFlags', 'Service', 'ClassGUID', 'Driver', 'Capabilities', 'DeviceDesc', 'Mfg')) {
        if ($p.PSObject.Properties.Name -contains $n) { Say ("   {0,-14} = {1}" -f $n, $p.$n) }
    }
    $lc = Join-Path $reg 'LogConf'
    if (Test-Path $lc) {
        Say '   --- LogConf（BootConfig = 系统分配给它的资源）---'
        $item = Get-Item $lc
        foreach ($vn in $item.GetValueNames()) {
            $val = $item.GetValue($vn)
            if ($val -is [byte[]]) {
                $hex = ($val | ForEach-Object { $_.ToString('X2') }) -join ' '
                Say ("     {0}（{1} 字节）: {2}" -f $vn, $val.Length, $hex)
            } else { Say ("     {0} = {1}" -f $vn, $val) }
        }
    } else { Say '   !! LogConf 不存在 —— 说明从未成功分配过硬件资源' }
    $dp = Join-Path $reg 'Device Parameters'
    if (Test-Path $dp) {
        $dv = Get-Item $dp
        Say '   --- Device Parameters ---'
        foreach ($vn in $dv.GetValueNames()) {
            $val = $dv.GetValue($vn)
            if ($val -is [byte[]]) { $val = '[' + $val.Length + ' 字节]' }
            Say ("     {0} = {1}" -f $vn, $val)
        }
    }
} else { Say '   !! Enum 注册表键不存在' }

Say ''
Say '########## C. ★ 驱动从 GPU 里读出来的硬件信息（最关键）##########'
Say '   这些值只能由驱动跟 GPU 通信后才能填出来，不是 INF 里的静态文本。'
$cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
$subs = @(Get-ChildItem $cls -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match '^\d{4}$' })
foreach ($sk in $subs) {
    $ip = Get-ItemProperty $sk.PSPath
    Say ('--- 子键 ' + $sk.PSChildName + ' : ' + $ip.DriverDesc)
    foreach ($n in @('Service', 'InfPath', 'MatchingDeviceId', 'DriverVersion', 'DriverDate', 'ProviderName')) {
        if ($ip.PSObject.Properties.Name -contains $n) { Say ("     {0,-20} = {1}" -f $n, $ip.$n) }
    }
    $hi = @($ip.PSObject.Properties | Where-Object { $_.Name -like 'HardwareInformation*' })
    if ($hi.Count -gt 0) {
        Say '     --- HardwareInformation ---'
        foreach ($pp in $hi) {
            $v = $pp.Value
            if ($v -is [byte[]]) { $v = '[' + $v.Length + ' 字节]' }
            Say ("       {0,-40} = {1}" -f $pp.Name, $v)
        }
    } else { Say '     (没有 HardwareInformation 值)' }
}
if ($subs.Count -eq 0) { Say '   !! 显示类键下没有 0000/0001 子键' }

Say ''
Say '########## D. 驱动文件（谁在驱动它、版本、日期）##########'
Say '   --- 服务 ImagePath ---'
foreach ($sv in @('amdkmdap', 'amdkmdag', 'igfx', 'AMD External Events Utility')) {
    $k = "HKLM:\SYSTEM\CurrentControlSet\Services\$sv"
    if (Test-Path $k) {
        $sp = Get-ItemProperty $k
        Say ("   {0,-28} ImagePath = {1}" -f $sv, $sp.ImagePath)
        Say ("   {0,-28} Start={1}  Type={2}" -f '', $sp.Start, $sp.Type)
    } else { Say ("   {0,-28} 服务键不存在" -f $sv) }
}
Say '   --- 驱动文件本体 ---'
$drvdir = 'C:\Windows\System32\drivers'
foreach ($f in @('atikmpag.sys', 'atikmdag.sys', 'amdkmdag.sys', 'amdkmdap.sys', 'amdkmdap.sys', 'igdkmd64.sys', 'igfxEM.sys')) {
    $fp = Join-Path $drvdir $f
    if (Test-Path $fp) {
        $i = Get-Item $fp
        $vi = $i.VersionInfo
        $ver = ''
        if ($vi) { $ver = $vi.FileVersion }
        Say ("   {0,-16} 版本={1,-22} 日期={2}  大小={3:N1} MB" -f $f, $ver, $i.LastWriteTime.ToString('yyyy-MM-dd'), ($i.Length / 1MB))
    }
}
Say '   --- AMD 驱动包在 DriverStore 里的位置 ---'
# 注意：别用 -match 'ati|amd'，那会把所有 "..._amd64_..." 目录全匹配进来（刷屏几百行）。
$ds = @(Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '^(ati|amd)[a-z0-9]*\.inf_' })
if ($ds.Count -gt 0) {
    foreach ($d in $ds) { Say ('   ' + $d.Name) }
} else { Say '   (没找到 —— 可能是 OEM 包，看上面 InfPath=oem4.inf)' }

Say ''
Say '########## E. 设备电源状态（D0=全开 / D3=关闭）##########'
foreach ($pair in @(@('AMD 独显', $amdId), @('Intel 核显', $intId))) {
    $pd = Get-PnpDeviceProperty -InstanceId $pair[1] -KeyName 'DEVPKEY_Device_PowerData' -ErrorAction SilentlyContinue
    if ($pd -and $pd.Data -is [byte[]]) {
        $b = $pd.Data
        $hex = ($b | ForEach-Object { $_.ToString('X2') }) -join ' '
        $ver = [BitConverter]::ToUInt32($b, 0)
        $st = [BitConverter]::ToUInt32($b, 4)
        $map = @('D0 (全开)', 'D1', 'D2', 'D3 (关闭)')
        $stxt = "$st"
        if ($st -lt 4) { $stxt = $map[$st] }
        Say ("   {0,-10} 原始字节: {1}" -f $pair[0], $hex)
        Say ("   {0,-10} Version={1}  当前设备电源状态={2}" -f '', $ver, $stxt)
    } else { Say ("   {0,-10} 取不到 PowerData" -f $pair[0]) }
}

Say ''
Say '########## F. 设备时间线（什么时候被识别/最近一次到达）##########'
foreach ($k in @('DEVPKEY_Device_InstallDate', 'DEVPKEY_Device_FirstInstallDate', 'DEVPKEY_Device_LastArrivalDate', 'DEVPKEY_Device_LastRemovalDate', 'DEVPKEY_Device_LocationInfo', 'DEVPKEY_Device_BusNumber')) {
    $v = Get-PnpDeviceProperty -InstanceId $amdId -KeyName $k -ErrorAction SilentlyContinue
    if ($v) { Say ("   {0,-36} = {1}" -f $k, $v.Data) }
}

Say ''
Say '########## G. 最近的显示/AMD 相关系统事件（近 3 天）##########'
$ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = (Get-Date).AddDays(-3) } -MaxEvents 500 -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Display|amd|ati|Kernel-PnP|WHEA|dxgkrnl' })
if ($ev.Count -gt 0) {
    Say ("   命中 {0} 条，列最近 20 条：" -f $ev.Count)
    $ev | Select-Object -First 20 | ForEach-Object {
        $m = ($_.Message -replace '\s+', ' ')
        if ($m.Length -gt 110) { $m = $m.Substring(0, 110) + '...' }
        Say ("   {0:MM-dd HH:mm:ss} [{1}] {2}" -f $_.TimeCreated, $_.LevelDisplayName, $_.ProviderName)
        Say ("        " + $m)
    }
} else { Say '   没有相关事件' }

Say ''
Say '########## H. 汇总 ##########'
Say ("   AMD 设备状态 = " + (Get-PnpDevice -InstanceId $amdId).Status)
Say ("   Intel 设备状态 = " + (Get-PnpDevice -InstanceId $intId).Status)
Say '   （本节不判断"能不能渲染"，那必须真的渲染一次才算）'
Say '########## 完 ##########'
