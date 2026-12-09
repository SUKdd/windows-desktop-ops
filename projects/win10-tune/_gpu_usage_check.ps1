# 只读诊断：两个显卡分别在不在工作（不改任何东西）
$ErrorActionPreference = 'SilentlyContinue'

function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(40) + ' : ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  双显卡工作状态诊断（只读）                   #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

# ---------------------------------------------------------------- 1
Sec '1. 显示类设备清单'
$AllDisp = @(Get-PnpDevice -Class Display)
foreach ($Disp in $AllDisp) {
    Write-Host ('  [' + $Disp.Status + ']  ' + $Disp.FriendlyName)
    Write-Host ('         ' + $Disp.InstanceId) -ForegroundColor DarkGray
}
KV '显示类设备总数' $AllDisp.Count

# ---------------------------------------------------------------- 2
Sec '2. 每张卡：问题代码 + 子设备（接了几个屏）'
foreach ($Disp in $AllDisp) {
    $Prob = (Get-PnpDeviceProperty -InstanceId $Disp.InstanceId -KeyName 'DEVPKEY_Device_ProblemCode' -ErrorAction SilentlyContinue).Data
    $KidsRaw = (Get-PnpDeviceProperty -InstanceId $Disp.InstanceId -KeyName 'DEVPKEY_Device_Children' -ErrorAction SilentlyContinue).Data
    $Kids = @($KidsRaw | Where-Object { $_ })
    KV ($Disp.FriendlyName + ' | 问题代码') $Prob
    KV ($Disp.FriendlyName + ' | 子设备数') $Kids.Count
    foreach ($Kid in $Kids) { Write-Host ('        子: ' + $Kid) -ForegroundColor DarkGray }
}

# ---------------------------------------------------------------- 3
Sec '3. 显卡相关驱动服务'
$SvcNames = @('igfx', 'amdkmdap', 'amdkmdag', 'AMD External Events Utility', 'amdpsp', 'AtiPcie')
foreach ($SvcName in $SvcNames) {
    $SvcObj = Get-Service -Name $SvcName -ErrorAction SilentlyContinue
    if ($SvcObj) {
        $Col = if ($SvcObj.Status -eq 'Running') { 'Green' } else { 'DarkGray' }
        Write-Host ('  [' + $SvcObj.Status + ' / ' + $SvcObj.StartType + '] ' + $SvcName) -ForegroundColor $Col
    } else {
        Write-Host ('  [不存在] ' + $SvcName) -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------- 4
Sec '4. 内屏挂在谁下面（PX 模式下内屏必然在核显上）'
foreach ($Mon in @(Get-PnpDevice -Class Monitor)) {
    $Parent = (Get-PnpDeviceProperty -InstanceId $Mon.InstanceId -KeyName 'DEVPKEY_Device_Parent' -ErrorAction SilentlyContinue).Data
    Write-Host ('  ' + $Mon.FriendlyName + '  [' + $Mon.Status + ']')
    Write-Host ('        实例: ' + $Mon.InstanceId) -ForegroundColor DarkGray
    Write-Host ('        父设备: ' + $Parent) -ForegroundColor DarkGray
}

# ---------------------------------------------------------------- 5
Sec '5. GPU 使用率计数器（有的话就能直接看谁在干活）'
$Ls = Get-Counter -ListSet 'GPU Engine' -ErrorAction SilentlyContinue
if ($Ls) {
    Write-Host '  [有] GPU Engine 计数器存在 —— 可直接读实时占用率' -ForegroundColor Green
} else {
    Write-Host '  [无] 没有 GPU Engine 计数器（老驱动不支持 WDDM 2.0）' -ForegroundColor Yellow
}

# ---------------------------------------------------------------- 6
Sec '6. 活动显示适配器（注册表 Control\Video）'
foreach ($Ad in @(Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Video' -ErrorAction SilentlyContinue)) {
    $Node = Join-Path $Ad.PSPath '0000'
    $Desc = (Get-ItemProperty $Node -Name 'DriverDesc' -ErrorAction SilentlyContinue).DriverDesc
    $Ver  = (Get-ItemProperty $Node -Name 'DriverVersion' -ErrorAction SilentlyContinue).DriverVersion
    if ($Desc) { KV $Ad.PSChildName ($Desc + '  (v' + $Ver + ')') }
}

# ---------------------------------------------------------------- 7
Sec '7. 显卡 Class 键（PowerXpress 代理链的证据）'
$ClassKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
foreach ($Idx in @('0000', '0001', '0002')) {
    $Node = Join-Path $ClassKey $Idx
    if (-not (Test-Path $Node)) { continue }
    $Desc = (Get-ItemProperty $Node -Name 'DriverDesc' -ErrorAction SilentlyContinue).DriverDesc
    if (-not $Desc) { continue }
    $Ver = (Get-ItemProperty $Node -Name 'DriverVersion' -ErrorAction SilentlyContinue).DriverVersion
    $Px  = (Get-ItemProperty $Node -Name 'ProxyLDA_Support' -ErrorAction SilentlyContinue).ProxyLDA_Support
    KV ($Idx + ' DriverDesc') $Desc
    KV ($Idx + ' DriverVersion') $Ver
    KV ($Idx + ' ProxyLDA_Support') $(if ($null -eq $Px) { '(无 —— 不是代理节点)' } else { $Px })
}

# ---------------------------------------------------------------- 8
Sec '8. 显示相关驱动是否已加载到内核'
$Want = @('atikmpag', 'atikmdag', 'igdkmd64', 'igfx', 'dxgkrnl', 'monitor')
foreach ($Drv in @(Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue)) {
    if ($Want -contains $Drv.Name.ToLower()) {
        KV ('驱动 ' + $Drv.Name) ($Drv.State + ' / ' + $Drv.StartMode)
    }
}

# ---------------------------------------------------------------- 9
Sec '9. 设备"上次到达"时间（看得出独显上次被重新初始化是何时）'
foreach ($Disp in $AllDisp) {
    $Arr = (Get-PnpDeviceProperty -InstanceId $Disp.InstanceId -KeyName 'DEVPKEY_Device_LastArrivalDate' -ErrorAction SilentlyContinue).Data
    KV ($Disp.FriendlyName + ' 上次到达') $Arr
}

# ---------------------------------------------------------------- 10
Sec '10. AMD 软件注册表（可切换显卡的应用配置在这里）'
foreach ($Rp in @('HKLM:\SOFTWARE\AMD', 'HKCU:\SOFTWARE\AMD')) {
    if (Test-Path $Rp) {
        Write-Host ('  [有] ' + $Rp) -ForegroundColor Green
        foreach ($Sub in @(Get-ChildItem $Rp -ErrorAction SilentlyContinue | Select-Object -First 20)) {
            Write-Host ('        ' + $Sub.PSChildName) -ForegroundColor DarkGray
        }
    } else {
        Write-Host ('  [无] ' + $Rp) -ForegroundColor DarkGray
    }
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
