# 装机前体检（只读）—— 给"妹妹学习用"做准备
# 绝不写注册表、绝不装东西，只读。
$ErrorActionPreference = 'SilentlyContinue'

function Sec($t) {
    Write-Host ''
    Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan
}
function KV($k, $v) {
    Write-Host ('  ' + $k.PadRight(14) + ': ' + $v)
}

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  老机器装机前体检（只读，不改任何东西）      #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))
Write-Host ('主机: ' + $env:COMPUTERNAME + '    当前用户: ' + $env:USERNAME)

# ---------------------------------------------------------------- 1
Sec '1. 系统版本'
try {
    $cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    KV '产品名'   $cv.ProductName
    KV '版本号'   ($cv.DisplayVersion + '  (Build ' + $cv.CurrentBuild + '.' + $cv.UBR + ')')
    KV '版本标识' $cv.EditionID
    KV '注册所有者' $cv.RegisteredOwner
    $id = [int]$cv.InstallDate
    KV '系统安装日' ([datetime]'1970-01-01').AddSeconds($id).ToLocalTime().ToString('yyyy-MM-dd')
} catch { Write-Host ('  读取失败: ' + $_) -ForegroundColor Red }

# ---------------------------------------------------------------- 2
Sec '2. CPU / 内存'
try {
    $cpu = (Get-ItemProperty 'HKLM:\HARDWARE\DESCRIPTION\System\CentralProcessor\0').ProcessorNameString
    KV 'CPU' $cpu.Trim()
    KV '核心/线程' ($env:NUMBER_OF_PROCESSORS + ' 逻辑处理器')
} catch {}
try {
    $cs = Get-CimInstance Win32_ComputerSystem
    KV '内存总量' ([math]::Round($cs.TotalPhysicalMemory / 1GB, 2).ToString() + ' GB')
    KV '机型' ($cs.Manufacturer + ' ' + $cs.Model)
} catch { Write-Host '  内存读取失败' -ForegroundColor Red }
try {
    $sticks = Get-CimInstance Win32_PhysicalMemory
    $i = 0
    foreach ($s in $sticks) {
        $i++
        KV ('  内存条 ' + $i) ([math]::Round($s.Capacity / 1GB, 0).ToString() + ' GB  ' + $s.Speed + 'MHz  ' + $s.DeviceLocator)
    }
} catch {}
try {
    $os = Get-CimInstance Win32_OperatingSystem
    KV '可用内存' ([math]::Round($os.FreePhysicalMemory / 1MB, 2).ToString() + ' GB')
} catch {}

# ---------------------------------------------------------------- 3
Sec '3. 磁盘空间（能不能装得下）'
try {
    Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" | ForEach-Object {
        $t = [math]::Round($_.Size / 1GB, 1)
        $f = [math]::Round($_.FreeSpace / 1GB, 1)
        KV ($_.DeviceID) ($f.ToString() + ' GB 可用 / ' + $t.ToString() + ' GB 总计   (' + [math]::Round($f / $t * 100, 0) + '% 空闲)')
    }
} catch { Write-Host '  磁盘读取失败' -ForegroundColor Red }

# ---------------------------------------------------------------- 4
Sec '4. 网络：现在能不能上网'
$probe = @(
    @{ n = '网关';     h = (Get-NetRoute -DestinationPrefix '0.0.0.0/0').NextHop | Select-Object -First 1; p = 0 },
    @{ n = '百度 :443'; h = 'www.baidu.com'; p = 443 },
    @{ n = '微软 :443'; h = 'www.microsoft.com'; p = 443 }
)
foreach ($x in $probe) {
    if (-not $x.h) { KV $x.n '无默认网关'; continue }
    if ($x.p -eq 0) {
        $ok = Test-Connection -ComputerName $x.h -Count 1 -Quiet
        KV $x.n ($x.h + '  ' + $(if ($ok) { '通' } else { '不通' }))
    } else {
        $r = Test-NetConnection -ComputerName $x.h -Port $x.p -WarningAction SilentlyContinue
        KV $x.n ($x.h + '  TCP ' + $(if ($r.TcpTestSucceeded) { '通' } else { '不通' }))
    }
}
KV 'DNS 服务器' ((Get-DnsClientServerAddress -AddressFamily IPv4 | Where-Object { $_.ServerAddresses } | Select-Object -First 1).ServerAddresses -join ', ')
try {
    $px = Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
    KV '系统代理' ($(if ($px.ProxyEnable -eq 1) { '开启 -> ' + $px.ProxyServer } else { '未开启' }))
} catch {}
$hostsHit = Select-String -Path 'C:\Windows\System32\drivers\etc\hosts' -Pattern 'Steam\+\+' -SimpleMatch
KV 'hosts 被劫持' ($(if ($hostsHit) { '是（Steam++ 段存在，' + $hostsHit.Count + ' 处）' } else { '否' }))

# ---------------------------------------------------------------- 5
Sec '5. 显示'
try {
    Add-Type -AssemblyName System.Windows.Forms
    $b = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    KV '分辨率' ($b.Width.ToString() + ' x ' + $b.Height.ToString())
} catch {}
try {
    Get-PnpDevice -Class Monitor -Status OK | ForEach-Object { KV '  监视器' ($_.FriendlyName + '   ' + $_.InstanceId) }
} catch {}

# ---------------------------------------------------------------- 6
Sec '6. 已装软件（可能不全，看注册表登记的）'
$keys = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
$apps = @()
foreach ($k in $keys) {
    $apps += Get-ItemProperty $k | Where-Object {
        $_.DisplayName -and (-not $_.SystemComponent) -and (-not $_.ParentKeyName)
    } | Select-Object DisplayName, DisplayVersion, Publisher, EstimatedSize, InstallDate
}
$apps = $apps | Sort-Object DisplayName -Unique
KV '登记条目数' $apps.Count
Write-Host ''
foreach ($a in $apps) {
    $sz = if ($a.EstimatedSize) { [math]::Round($a.EstimatedSize / 1024, 0).ToString() + 'MB' } else { '  -  ' }
    $dt = if ($a.InstallDate -and $a.InstallDate.Length -eq 8) { $a.InstallDate.Substring(0,4) + '-' + $a.InstallDate.Substring(4,2) + '-' + $a.InstallDate.Substring(6,2) } else { '        ' }
    Write-Host ('  ' + $dt + '  ' + $sz.PadLeft(7) + '  ' + $a.DisplayName)
}

# ---------------------------------------------------------------- 7
Sec '7. 学习刚需到位情况'
$want = [ordered]@{
    '办公套件 Office/WPS' = 'Microsoft Office|WPS Office|LibreOffice|OnlyOffice'
    '浏览器 Chrome/Edge'  = 'Google Chrome|Microsoft Edge|Firefox'
    '解压 7-Zip/WinRAR'   = '7-Zip|WinRAR|Bandizip|360压缩|好压'
    'PDF 阅读'            = 'Adobe|Foxit|SumatraPDF|PDF'
    '视频播放'            = 'VLC|PotPlayer|暴风|QQ影音|MPC'
    '微信'                = '微信|WeChat'
    'QQ'                  = 'QQ'
    '腾讯会议'            = '腾讯会议|Tencent Meeting'
    '钉钉'                = 'DingTalk|钉钉'
    '学习通/超星'         = '学习通|超星|Chaoxing'
    '中国大学MOOC'        = '中国大学|MOOC'
    '雨课堂/智慧树'       = '雨课堂|智慧树|Zhihuishu'
    '网易有道/词典'       = '有道|Youdao|欧路|Eudic|金山词霸'
    '笔记 OneNote/印象'   = 'OneNote|印象笔记|Evernote|Obsidian'
    '云盘 百度/阿里'      = '百度网盘|阿里云盘|夸克'
    '杀毒/安全'           = 'Defender|360|火绒|腾讯电脑管家|金山毒霸'
    '输入法(第三方)'      = '搜狗输入法|QQ输入法|百度输入法'
    '驱动管理'            = '驱动精灵|驱动人生|360驱动'
}
foreach ($w in $want.GetEnumerator()) {
    $pat = $w.Value
    $hit = $apps | Where-Object { $_.DisplayName -match $pat } | Select-Object -First 2
    $mark = if ($hit) { '[有]' } else { '[无]' }
    $col  = if ($hit) { 'Green' } else { 'DarkGray' }
    Write-Host ('  ' + $mark + ' ' + $w.Key.PadRight(22) + ' ' + (($hit | ForEach-Object { $_.DisplayName }) -join ' / ')) -ForegroundColor $col
}

# ---------------------------------------------------------------- 8
Sec '8. 本机账户（要不要给妹妹单开一个）'
try {
    Get-LocalUser | ForEach-Object {
        $adm = if ((Get-LocalGroupMember -Group Administrators | Where-Object { $_.Name -like ('*' + $_.Name) })) { '' } else { '' }
        Write-Host ('  ' + $_.Name.PadRight(20) + ' 启用=' + $_.Enabled.ToString().PadRight(6) + ' 上次登录=' + $_.LastLogon)
    }
} catch { Write-Host '  账户读取失败' -ForegroundColor Red }

# ---------------------------------------------------------------- 9
Sec '9. 自启项 / 常驻（学习机要安静）'
try {
    Get-CimInstance Win32_StartupCommand | ForEach-Object {
        Write-Host ('  [' + $_.Location + '] ' + $_.Name + '  ->  ' + $_.Command)
    }
} catch {}

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  体检结束，没有改动任何东西                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
