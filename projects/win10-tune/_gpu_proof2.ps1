# _gpu_proof2.ps1 -- 只读：解码驱动从 GPU 读到的硬件信息 + 资源分配对比
$ErrorActionPreference = 'SilentlyContinue'
function Say($s) { Write-Host $s }

$amdId = 'PCI\VEN_1002&DEV_6760&SUBSYS_166E103C&REV_00\4&189A9B7F&0&0008'
$intId = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'

Say '########## 1. ★ 解码 HardwareInformation（驱动从显卡 VBIOS/寄存器读出来的）##########'
Say '   要读出这些，显卡必须上电、并且能响应驱动的读取。'
$cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
foreach ($sk in @(Get-ChildItem $cls -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match '^\d{4}$' })) {
    $ip = Get-ItemProperty $sk.PSPath
    Say ('--- 子键 ' + $sk.PSChildName + ' : ' + $ip.DriverDesc)
    $hi = @($ip.PSObject.Properties | Where-Object { $_.Name -like 'HardwareInformation*' })
    foreach ($pp in $hi) {
        $b = $pp.Value
        if ($b -is [byte[]]) {
            $u = ([Text.Encoding]::Unicode.GetString($b) -replace '[^\x20-\x7E]', ' ').Trim()
            $a = ([Text.Encoding]::ASCII.GetString($b) -replace '[^\x20-\x7E]', ' ').Trim()
            $u = $u -replace '\s{2,}', ' '
            $a = $a -replace '\s{2,}', ' '
            Say ("   {0,-38} 原始 {1} 字节" -f $pp.Name, $b.Length)
            Say ("       UNICODE 解读 : " + $u)
            Say ("       ASCII   解读 : " + $a)
        } else {
            Say ("   {0,-38} = {1}" -f $pp.Name, $b)
        }
    }
}

Say ''
Say '########## 2. 系统分配给两张卡的资源（对比看）##########'
foreach ($pair in @(@('AMD 独显', $amdId), @('Intel 核显', $intId))) {
    Say ('--- ' + $pair[0])
    $res = Get-PnpDeviceProperty -InstanceId $pair[1] -KeyName 'DEVPKEY_Device_Resources' -ErrorAction SilentlyContinue
    if ($res -and $res.Data) {
        $txt = ($res.Data | Out-String)
        foreach ($ln in ($txt -split "`r?`n")) {
            if ($ln.Trim()) { Say ('     ' + $ln.Trim()) }
        }
    } else { Say '     DEVPKEY_Device_Resources 取不到或为空' }
    $lc = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $pair[1] + '\LogConf'
    if (Test-Path $lc) {
        $item = Get-Item $lc
        $names = @($item.GetValueNames())
        if ($names.Count -eq 0) { Say '     LogConf 存在但没有任何值' }
        foreach ($vn in $names) {
            $v = $item.GetValue($vn)
            if ($v -is [byte[]]) {
                Say ("     {0}（{1} 字节）= {2}" -f $vn, $v.Length, (($v | ForEach-Object { $_.ToString('X2') }) -join ' '))
            } else {
                Say ("     {0} = {1}" -f $vn, $v)
            }
        }
    } else { Say '     LogConf 键不存在' }
}

Say ''
Say '########## 3. 两个设备节点的状态字对比 ##########'
foreach ($pair in @(@('AMD 独显', $amdId), @('Intel 核显', $intId))) {
    $d = Get-PnpDevice -InstanceId $pair[1] -ErrorAction SilentlyContinue
    $v = Get-PnpDeviceProperty -InstanceId $pair[1] -KeyName 'DEVPKEY_Device_DevNodeStatus' -ErrorAction SilentlyContinue
    Say ("   {0,-10} Status={1,-6} DevNodeStatus={2}" -f $pair[0], $d.Status, $v.Data)
}

Say ''
Say '########## 4. 最近一次"到达"（开机时被 PCI 总线重新识别）##########'
foreach ($pair in @(@('AMD 独显', $amdId), @('Intel 核显', $intId))) {
    $v = Get-PnpDeviceProperty -InstanceId $pair[1] -KeyName 'DEVPKEY_Device_LastArrivalDate' -ErrorAction SilentlyContinue
    Say ("   {0,-10} LastArrival = {1}" -f $pair[0], $v.Data)
}
Say '########## 完 ##########'
