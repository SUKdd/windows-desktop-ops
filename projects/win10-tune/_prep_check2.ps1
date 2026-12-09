# 精确确认：字体 + 显示现状（只读）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(18) + ': ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  字体 + 显示 精确确认（只读）               #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

# ---------------------------------------------------------------- 1 字体
Sec '1. 中文字体（按英文名精确查）'
$freg = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
$names = @($freg.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { $_.Name })
$need = [ordered]@{
    '宋体 SimSun'        = 'SimSun'
    '新宋体 NSimSun'     = 'NSimSun'
    '黑体 SimHei'        = 'SimHei'
    '微软雅黑 YaHei'     = 'Microsoft YaHei'
    '楷体 KaiTi'         = 'KaiTi'
    '仿宋 FangSong'      = 'FangSong'
    '等线 DengXian'      = 'DengXian'
    '隶书 LiSu'          = 'LiSu'
    '幼圆 YouYuan'       = 'YouYuan'
    '华文楷体 STKaiti'   = 'STKaiti'
    '华文中宋 STZhongsong' = 'STZhongsong'
    '方正舒体'           = 'FZShuTi'
}
foreach ($n in $need.GetEnumerator()) {
    $hit = @($names | Where-Object { $_ -like ('*' + $n.Value + '*') })
    $mark = if ($hit.Count) { '[有]' } else { '[缺]' }
    $col = if ($hit.Count) { 'Green' } else { 'Red' }
    Write-Host ('  ' + $mark + ' ' + $n.Key.PadRight(22) + ($hit -join ' | ')) -ForegroundColor $col
}
Write-Host '  --- 字体文件里有没有这些 ---'
foreach ($f in @('simsun.ttc', 'simhei.ttf', 'msyh.ttc', 'msyhbd.ttc', 'simkai.ttf', 'simfang.ttf', 'Deng.ttf', 'times.ttf', 'timesbd.ttf', 'timesi.ttf')) {
    $p = 'C:\Windows\Fonts\' + $f
    Write-Host ('    ' + $(if (Test-Path $p) { '[有]' } else { '[缺]' }) + ' ' + $f) -ForegroundColor $(if (Test-Path $p) { 'Green' } else { 'Red' })
}

# ---------------------------------------------------------------- 2 显示
Sec '2. 显示：谁在驱动内屏'
Write-Host '  --- 两个显示类注册键 ---'
$base = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
foreach ($n in @('0000', '0001')) {
    $p = $base + '\' + $n
    if (-not (Test-Path $p)) { continue }
    $v = Get-ItemProperty $p
    Write-Host ('  [' + $n + '] ' + $v.DriverDesc) -ForegroundColor Yellow
    KV '    ProviderName' $v.ProviderName
    KV '    InfPath' $v.InfPath
    KV '    MatchingDeviceId' $v.MatchingDeviceId
    KV '    InstalledDisplayDrivers' $v.InstalledDisplayDrivers
    KV '    UserModeDriverName' $v.UserModeDriverName
    KV '    OpenGLDriverName' $v.OpenGLDriverName
    KV '    Save 残留' $v.UserModeDriverNameSave
}

Write-Host '  --- Intel 驱动文件在不在 ---'
foreach ($d in @('igdumd64.dll', 'igd10umd64.dll', 'ig4icd64.dll', 'igfxcmrt64.dll')) {
    $p1 = 'C:\Windows\System32\' + $d
    $found = Test-Path $p1
    $ver = if ($found) { (Get-Item $p1).VersionInfo.FileVersion } else { '' }
    Write-Host ('    ' + $(if ($found) { '[有]' } else { '[缺]' }) + ' ' + $d.PadRight(18) + $ver) -ForegroundColor $(if ($found) { 'Green' } else { 'Red' })
}
Write-Host '  --- AMD 驱动文件在不在 ---'
foreach ($d in @('atikmdag.sys', 'atikmpag.sys', 'aticfx64.dll', 'amdkmdap')) {
    $p1 = 'C:\Windows\System32\' + $d
    $p2 = 'C:\Windows\System32\drivers\' + $d
    Write-Host ('    ' + $(if ((Test-Path $p1) -or (Test-Path $p2)) { '[有]' } else { '[缺]' }) + ' ' + $d)
}

Write-Host '  --- 内屏 / 输出 ---'
Get-PnpDevice -Class Monitor | ForEach-Object { KV ('  监视器 ' + $_.Status) ($_.FriendlyName + '   ' + $_.InstanceId) }
Get-PnpDevice -Class Display | ForEach-Object { KV ('  显卡 ' + $_.Status) ($_.FriendlyName + '  Problem=' + $_.Problem) }

Write-Host '  --- 亮度是否可调 ---'
$b = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightness -ErrorAction SilentlyContinue
if ($b) { KV '  亮度' ('当前 ' + $b.CurrentBrightness + '%  可调级别数 ' + $b.Level) } else { Write-Host '    WMI 亮度接口不可用（内屏可能不是由核显驱动）' -ForegroundColor Yellow }
$bm = Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorBrightnessMethods -ErrorAction SilentlyContinue
KV '  亮度调节接口' ($(if ($bm) { '有' } else { '无' }))

Write-Host '  --- 硬件加速（DWM） ---'
KV '  dwm 进程' (@(Get-Process dwm -ErrorAction SilentlyContinue).Count.ToString() + ' 个')
$dwm = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\Dwm' -ErrorAction SilentlyContinue
KV '  Composition' $dwm.Composition

Write-Host '  --- 显示器 EDID 信息 ---'
Get-CimInstance -Namespace 'root\wmi' -ClassName WmiMonitorID -ErrorAction SilentlyContinue | ForEach-Object {
    $n = -join ($_.UserFriendlyName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ })
    $m = -join ($_.ManufacturerName | Where-Object { $_ -ne 0 } | ForEach-Object { [char]$_ })
    KV '  EDID' ($m + ' / ' + $n + '   ' + $_.InstanceName)
}

# ---------------------------------------------------------------- 3
Sec '3. 能不能自动装 Intel 驱动'
$wu = Get-Service wuauserv
KV 'Windows Update' $wu.Status
$pkg = Get-WindowsDriver -Online -ErrorAction SilentlyContinue | Where-Object { $_.ClassName -eq 'Display' }
if ($pkg) { $pkg | ForEach-Object { KV ('  DriverStore ' + $_.Driver) ($_.ProviderName + '  ' + $_.Version + '  ' + $_.OriginalFileName) } } else { Write-Host '  DriverStore 里没有显示类驱动包' -ForegroundColor Yellow }
$inf = Get-ChildItem 'C:\Windows\INF\oem*.inf' | ForEach-Object { $_.Name }
KV 'oem*.inf 数量' $inf.Count

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  确认结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
