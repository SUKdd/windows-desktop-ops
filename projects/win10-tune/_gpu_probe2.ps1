# _gpu_probe2.ps1 —— 补取证：判定 Service=AMDKMDAP 是"被写坏"还是"AMD 代理驱动正常设计"
# 纯只读。

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$OUTDIR = 'C:\更新改造\win10-tune\_reports'
if (-not (Test-Path $OUTDIR)) { New-Item -ItemType Directory -Path $OUTDIR -Force | Out-Null }
$OUT = Join-Path $OUTDIR 'gpu_probe2.txt'

$lines = New-Object System.Collections.ArrayList
function Emit([string]$s = '') { [void]$lines.Add([string]$s); Write-Output ([string]$s) }
function Head([string]$t) { Emit ''; Emit ('=' * 78); Emit ('  ' + $t); Emit ('=' * 78) }
function Sub([string]$t) { Emit ''; Emit ('--- ' + $t + ' ---') }

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$kI = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST

Head '1. ★ 决定重绑结果的硬件 ID（重扫时会拿这些去匹配 INF）'
foreach ($n in 'HardwareID', 'CompatibleIDs') {
    $v = (Get-ItemProperty $kI -Name $n -ErrorAction SilentlyContinue).$n
    if ($v) { Emit ('  ' + $n + ' :'); $v | ForEach-Object { Emit ('      ' + $_) } }
    else { Emit ('  ' + $n + ' : (无)') }
}

Head '2. ★ 如果现在立刻重扫，哪些 INF 会匹配？'
Sub '所有 oem*.inf 里命中 DEV_0116 的'
Select-String -Path 'C:\Windows\INF\oem*.inf' -Pattern 'DEV_0116' -SimpleMatch -ErrorAction SilentlyContinue |
    ForEach-Object { Emit ('  ' + $_.Filename + ' : ' + $_.Line.Trim()) }

Sub '所有 oem*.inf 里命中 CC_0300 / CC_0301 / CC_0302 的（类通用匹配）'
$cc = Select-String -Path 'C:\Windows\INF\oem*.inf' -Pattern 'CC_0300', 'CC_0301', 'CC_0302' -SimpleMatch -ErrorAction SilentlyContinue
if ($cc) { $cc | ForEach-Object { Emit ('  ' + $_.Filename + ' : ' + $_.Line.Trim()) } } else { Emit '  (无)' }

Sub '所有 oem*.inf 里命中 VEN_8086 的'
Select-String -Path 'C:\Windows\INF\oem*.inf' -Pattern 'VEN_8086' -SimpleMatch -ErrorAction SilentlyContinue |
    Group-Object Filename | ForEach-Object { Emit ('  ' + $_.Name + '   命中 ' + $_.Count + ' 行') }

Head '3. oem4.inf（AMD）关键内容'
$o4 = Get-Content 'C:\Windows\INF\oem4.inf' -ErrorAction SilentlyContinue
Sub '[Version]'
$o4 | Select-String -Pattern '^(Signature|Class|ClassGuid|Provider|DriverVer|CatalogFile)' | ForEach-Object { Emit ('  ' + $_.Line.Trim()) }
Sub 'AddService / AddReg / CoInstallers'
$o4 | Select-String -Pattern 'AddService|CoInstallers|AddReg\s*=' | ForEach-Object { Emit ('  ' + $_.Line.Trim()) }
Sub '[Manufacturer] 段'
$inMfg = $false
foreach ($l in $o4) {
    if ($l -match '^\[Manufacturer\]') { $inMfg = $true; Emit ('  ' + $l.Trim()); continue }
    if ($inMfg) {
        if ($l -match '^\[') { break }
        if ($l.Trim()) { Emit ('  ' + $l.Trim()) }
    }
}

Head '4. oem5.inf（Intel）关键内容'
$o5 = Get-Content 'C:\Windows\INF\oem5.inf' -ErrorAction SilentlyContinue
Sub '[Version]'
$o5 | Select-String -Pattern '^(Signature|Class|ClassGuid|Provider|DriverVer|CatalogFile)' | ForEach-Object { Emit ('  ' + $_.Line.Trim()) }
Sub 'AddService / AddReg / CoInstallers'
$o5 | Select-String -Pattern 'AddService|CoInstallers|AddReg\s*=' | ForEach-Object { Emit ('  ' + $_.Line.Trim()) }
Sub '含 8086 的行（前 12 条）'
$o5 | Select-String -Pattern '8086' | Select-Object -First 12 | ForEach-Object { Emit ('  ' + $_.Line.Trim()) }

Head '5. ★ amdkmdap 服务到底加载的是哪个 sys 文件'
$svcKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\amdkmdap'
if (Test-Path $svcKey) {
    $p = Get-ItemProperty $svcKey -ErrorAction SilentlyContinue
    Emit ('  ImagePath   = ' + $p.ImagePath)
    Emit ('  Start       = ' + $p.Start)
    Emit ('  Type        = ' + $p.Type)
    Emit ('  DisplayName = ' + $p.DisplayName)
    if ($p.Group) { Emit ('  Group       = ' + $p.Group) }
} else { Emit '  !! 键不存在' }

Sub 'atikmpag.sys / atikmdag.sys 等实际文件'
foreach ($f in 'atikmpag.sys', 'atikmdag.sys', 'amdkmdag.sys', 'amdkmdap.sys', 'igdkmd64.sys', 'igdkmd32.sys') {
    $p = 'C:\Windows\System32\drivers\' + $f
    if (Test-Path $p) {
        $fi = Get-Item $p
        $vi = $fi.VersionInfo
        Emit ('  ' + $f.PadRight(16) + ' ' + [math]::Round($fi.Length / 1KB) + ' KB  文件版本=' + $vi.FileVersion + '  改时间=' + $fi.LastWriteTime)
    } else {
        Emit ('  ' + $f.PadRight(16) + ' 不存在')
    }
}

Sub 'amdkmdag 服务（对照：AMD 主显示驱动）'
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services\amdkmdag'
if (Test-Path $k) {
    $p = Get-ItemProperty $k -ErrorAction SilentlyContinue
    Emit ('  ImagePath = ' + $p.ImagePath)
}

Head '6. ★ 类键 \0001（Intel）的全部值 —— 找有没有 AMD 的痕迹'
$ck = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
$cp = Get-ItemProperty $ck -ErrorAction SilentlyContinue
$cp.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Sort-Object Name | ForEach-Object {
    $val = $_.Value
    if ($val -is [array]) { $val = ($val -join ', ') }
    if ($val -ne $null -and "$val".Length -gt 200) { $val = "$val".Substring(0, 200) + ' …' }
    Emit ('  ' + $_.Name.PadRight(34) + ' = ' + $val)
}
Sub '\0001 的子键'
Get-ChildItem $ck -ErrorAction SilentlyContinue | ForEach-Object { Emit ('  ' + $_.PSChildName) }
Sub '类键 \0000（AMD）的 Provider / InfPath / MatchingDeviceId'
$ck0 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0000'
$cp0 = Get-ItemProperty $ck0 -ErrorAction SilentlyContinue
Emit ('  InfPath=' + $cp0.InfPath + '  Provider=' + $cp0.ProviderName + '  Matching=' + $cp0.MatchingDeviceId)

Head '7. ★ Driver Watchdog 原始消息（看它到底怎么说的）'
foreach ($id in 902, 903, 908, 909) {
    Sub ('事件 ID = ' + $id)
    try {
        $evs = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Kernel-PnP/Driver Watchdog'; Id = $id } -MaxEvents 2 -ErrorAction Stop
        foreach ($e in $evs) {
            Emit ('  [' + $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') + ']')
            $msg = $e.Message -replace "`r`n", ' | '
            Emit ('    ' + $msg)
        }
    } catch { Emit ('  读取失败: ' + $_.Exception.Message) }
}

Head '8. 设备当前 Problem 状态'
Get-PnpDevice -InstanceId $INTEL_INST -ErrorAction SilentlyContinue |
    Select-Object Status, Class, FriendlyName, Problem, ProblemDescription, Present, ConfigManagerErrorCode |
    Format-List | Out-String -Width 200 | ForEach-Object { Emit ($_.TrimEnd()) }

Head '9. DriverStore 里的 Intel / AMD 显示驱动包（精确匹配，避免被截断）'
Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '^(igdlh|igdlh64|kit\d|ki\d|iigd|amdkmpfd|c0\d{6}|cw\d{6}|u0\d{6}|atl|ativ|ch\d{5})' } |
    Sort-Object Name | ForEach-Object { Emit ('  ' + $_.Name + '   ' + $_.LastWriteTime) }
Sub '兜底：名字里含 igd 或 amdkm 的'
Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match 'igd|amdkm' } |
    Sort-Object Name | ForEach-Object { Emit ('  ' + $_.Name + '   ' + $_.LastWriteTime) }

Head '完成'
$lines | Out-File -FilePath $OUT -Encoding UTF8
Emit ('输出已存: ' + $OUT)
