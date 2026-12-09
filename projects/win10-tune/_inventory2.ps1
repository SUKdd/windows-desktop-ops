# 装机前体检 v2（只读）—— 避开 Test-NetConnection（会卡死直播台）
$ErrorActionPreference = 'SilentlyContinue'

function Sec($t) {
    Write-Host ''
    Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan
}
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(15) + ': ' + $v) }

function TcpProbe($h, $p, $ms) {
    $c = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $c.BeginConnect($h, $p, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne($ms, $false)) { $c.EndConnect($iar); return $true }
        return $false
    } catch { return $false } finally { try { $c.Close() } catch {} }
}
function DnsProbe($h) {
    try {
        $r = Resolve-DnsName -Name $h -Type A -QuickTimeout -ErrorAction Stop
        $ips = @($r | Where-Object { $_.IPAddress } | ForEach-Object { $_.IPAddress })
        if ($ips.Count) { return ($ips -join ',') } else { return '解析无 A 记录' }
    } catch { return '解析失败' }
}

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  装机前体检 v2（只读，不改任何东西）        #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

# ---------------------------------------------------------------- 4
Sec '4. 网络（快速探测，不再用 Test-NetConnection）'
KV 'DNS 服务器' ((Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object { $_.ServerAddresses } | Select-Object -First 1).ServerAddresses -join ', ')
foreach ($h in @('www.baidu.com', 'www.microsoft.com', 'www.wps.cn')) {
    KV ('DNS ' + $h) (DnsProbe $h)
}
foreach ($t in @(@('baidu.com', 443), @('microsoft.com', 443), @('wps.cn', 443), @('qq.com', 443), @('pan.baidu.com', 443))) {
    KV ('TCP ' + $t[0]) ($(if (TcpProbe $t[0] $t[1] 3000) { '通' } else { '不通' }))
}
try {
    $px = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
    KV '系统代理' ($(if ($px.ProxyEnable -eq 1) { '开启 -> ' + $px.ProxyServer } else { '未开启' }))
} catch {}
$hh = Select-String -Path 'C:\Windows\System32\drivers\etc\hosts' -Pattern 'Steam\+\+' -SimpleMatch
KV 'hosts 劫持' ($(if ($hh) { '是（Steam++ 段 ' + $hh.Count + ' 处）' } else { '否' }))

# ---------------------------------------------------------------- 5
Sec '5. 显示 / 音频 / 外设'
try {
    Add-Type -AssemblyName System.Windows.Forms
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    KV '分辨率' ($b.Width.ToString() + ' x ' + $b.Height.ToString())
} catch {}
Get-PnpDevice -Class Monitor -Status OK | ForEach-Object { KV '  监视器' $_.FriendlyName }
Get-PnpDevice -Class Display -Status OK | ForEach-Object { KV '  显卡' ($_.FriendlyName + '  [' + $_.Status + ']') }
Get-PnpDevice -Class Camera -Status OK | ForEach-Object { KV '  摄像头' $_.FriendlyName }
Get-PnpDevice -Class AudioEndpoint -Status OK | ForEach-Object { KV '  音频' $_.FriendlyName }
Get-PnpDevice -Class Printer -Status OK | ForEach-Object { KV '  打印机' $_.FriendlyName }
Get-PnpDevice -Class Bluetooth -Status OK | ForEach-Object { KV '  蓝牙' $_.FriendlyName }

# ---------------------------------------------------------------- 6
Sec '6. 有问题的设备（黄色感叹号）'
$bad = Get-PnpDevice | Where-Object { $_.Status -ne 'OK' -and $_.Status -ne 'Unknown' }
if ($bad) {
    $bad | ForEach-Object { KV $_.Status ($_.FriendlyName + '   ' + $_.InstanceId) }
} else { Write-Host '  没有异常设备' -ForegroundColor Green }

# ---------------------------------------------------------------- 7
Sec '7. LTSC 特有：缺什么'
$store = Get-AppxPackage -Name Microsoft.WindowsStore
KV '微软商店' ($(if ($store) { '有（版本 ' + $store.Version + '）' } else { '【无】LTSC 默认不带，UWP 应用装不了' }))
KV 'Edge 版本' ((Get-ItemProperty 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{56EB18F8-B008-4CBD-B6D2-8C97FE7E9062}').pv)
KV '.NET 4.x' ((Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full').Version)
KV '.NET 3.5' ((Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v3.5').Version)
$wmp = Test-Path 'C:\Program Files\Windows Media Player\wmplayer.exe'
KV 'WMP 播放器' ($(if ($wmp) { '有' } else { '【无】LTSC 默认移除，需可选功能加回' }))
$snip = Test-Path 'C:\Windows\System32\SnippingTool.exe'
KV '截图工具' ($(if ($snip) { '有（经典版）' } else { '【无】' }))
$psr = Test-Path 'C:\Windows\System32\psr.exe'
KV '问题步骤记录器' ($(if ($psr) { '有' } else { '无' }))
$wordpad = Test-Path 'C:\Program Files\Windows NT\Accessories\wordpad.exe'
KV '写字板' ($(if ($wordpad) { '有' } else { '【无】' }))
$paint = Test-Path 'C:\Windows\System32\mspaint.exe'
KV '画图' ($(if ($paint) { '有' } else { '无' }))
$def = Get-MpComputerStatus
KV 'Defender 实时' ($(if ($def.RealTimeProtectionEnabled) { '开启（建议保持）' } else { '关闭' }))
KV 'Defender 版本' $def.AMServiceVersion

# ---------------------------------------------------------------- 8
Sec '8. 中文字体（老师发的文档常缺字体）'
$freg = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'
$need = @('宋体', '黑体', '微软雅黑', '楷体', '仿宋', '仿宋_GB2312', '楷体_GB2312', '等线', '方正', 'Times New Roman', 'Arial', 'Calibri', 'Cambria', 'Symbol')
$names = ($freg.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { $_.Name })
KV '字体总数' $names.Count
foreach ($n in $need) {
    $hit = $names | Where-Object { $_ -like ('*' + $n + '*') } | Select-Object -First 1
    $mark = if ($hit) { '[有]' } else { '[缺]' }
    $col = if ($hit) { 'Green' } else { 'Red' }
    Write-Host ('  ' + $mark + ' ' + $n) -ForegroundColor $col
}

# ---------------------------------------------------------------- 9
Sec '9. 已装软件（注册表登记的）'
$keys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
$apps = @()
foreach ($k in $keys) {
    $apps += Get-ItemProperty $k | Where-Object { $_.DisplayName -and (-not $_.SystemComponent) -and (-not $_.ParentKeyName) } |
             Select-Object DisplayName, DisplayVersion, Publisher, EstimatedSize, InstallDate
}
$apps = $apps | Sort-Object DisplayName -Unique
KV '登记条目数' $apps.Count
Write-Host ''
foreach ($a in $apps) {
    $sz = if ($a.EstimatedSize) { [math]::Round($a.EstimatedSize / 1024, 0).ToString() + 'MB' } else { '-' }
    $dt = if ($a.InstallDate -and $a.InstallDate.Length -eq 8) { $a.InstallDate.Substring(0, 4) + '-' + $a.InstallDate.Substring(4, 2) + '-' + $a.InstallDate.Substring(6, 2) } else { '          ' }
    Write-Host ('  ' + $dt + '  ' + $sz.PadLeft(7) + '  ' + $a.DisplayName)
}

# ---------------------------------------------------------------- 10
Sec '10. 学习刚需到位情况'
$want = [ordered]@{
    '办公套件'        = 'Microsoft Office|WPS Office|LibreOffice|OnlyOffice|FreeOffice|SoftMaker'
    '浏览器'          = 'Google Chrome|Microsoft Edge|Firefox|360安全浏览器'
    '解压'            = '7-Zip|WinRAR|Bandizip|360压缩|好压'
    'PDF 阅读/编辑'   = 'Adobe|Foxit|SumatraPDF|PDF24|WPS'
    '视频播放'        = 'VLC|PotPlayer|暴风|QQ影音|MPC'
    '微信'            = '微信|WeChat'
    'QQ'              = 'QQ'
    '腾讯会议'        = '腾讯会议|Tencent Meeting'
    '钉钉'            = 'DingTalk|钉钉'
    '学习通/超星'     = '学习通|超星|Chaoxing'
    '中国大学MOOC'    = '中国大学|MOOC'
    '雨课堂/智慧树'   = '雨课堂|智慧树|Zhihuishu'
    '词典/翻译'       = '有道|Youdao|欧路|Eudic|金山词霸'
    '笔记'            = 'OneNote|印象笔记|Evernote|Obsidian|Notion'
    '云盘'            = '百度网盘|阿里云盘|夸克'
    '第三方输入法'    = '搜狗输入法|QQ输入法|百度输入法'
    '录屏/截图'       = 'Snipaste|PixPin|OBS|Bandicam'
    '驱动管理'        = '驱动精灵|驱动人生|360驱动'
}
foreach ($w in $want.GetEnumerator()) {
    $hit = $apps | Where-Object { $_.DisplayName -match $w.Value } | Select-Object -First 2
    $mark = if ($hit) { '[有]' } else { '[无]' }
    $col = if ($hit) { 'Green' } else { 'DarkGray' }
    Write-Host ('  ' + $mark + ' ' + $w.Key.PadRight(16) + ' ' + (($hit | ForEach-Object { $_.DisplayName }) -join ' / ')) -ForegroundColor $col
}

# ---------------------------------------------------------------- 11
Sec '11. 本机账户'
Get-LocalUser | ForEach-Object {
    Write-Host ('  ' + $_.Name.PadRight(20) + ' 启用=' + $_.Enabled.ToString().PadRight(6) + ' 上次登录=' + $_.LastLogon)
}
Write-Host ''
Write-Host '  管理员组成员:'
Get-LocalGroupMember -Group Administrators | ForEach-Object { Write-Host ('    ' + $_.Name) }

# ---------------------------------------------------------------- 12
Sec '12. 自启项（学习机要安静）'
Get-CimInstance Win32_StartupCommand | ForEach-Object {
    Write-Host ('  [' + $_.Location + '] ' + $_.Name)
    Write-Host ('      ' + $_.Command)
}

# ---------------------------------------------------------------- 13
Sec '13. 已装 Appx 应用（LTSC 一般很少）'
$ax = Get-AppxPackage | Where-Object { -not $_.IsFramework } | Select-Object -ExpandProperty Name
KV 'Appx 数量' $ax.Count
$ax | Sort-Object | ForEach-Object { Write-Host ('  ' + $_) }

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  体检结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
