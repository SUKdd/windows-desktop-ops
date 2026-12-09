# 只读：查 Internet Explorer 与 explorer.exe 的现状
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  IE / 资源管理器 现状（只读）                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Sec '1. Internet Explorer 程序文件'
foreach ($P in @('C:\Program Files\Internet Explorer\iexplore.exe', 'C:\Program Files (x86)\Internet Explorer\iexplore.exe')) {
    if (Test-Path $P) {
        $V = (Get-Item $P).VersionInfo
        Write-Host ('  [有] ' + $P) -ForegroundColor Green
        Write-Host ('      版本: ' + $V.FileVersion + '    产品: ' + $V.ProductName)
    } else {
        Write-Host ('  [无] ' + $P) -ForegroundColor DarkGray
    }
}

Sec '2. IE 相关的 Windows 可选功能状态'
$Feats = @(Get-WindowsOptionalFeature -Online -ErrorAction SilentlyContinue | Where-Object { $_.FeatureName -match 'Explorer|Internet' })
if ($Feats.Count -gt 0) {
    foreach ($F in $Feats) {
        Write-Host ('  ' + $F.FeatureName.PadRight(52) + ' = ' + $F.State)
    }
} else {
    Write-Host '  没有找到 IE 相关的可选功能' -ForegroundColor Yellow
}

Sec '3. 开始菜单 / 桌面 里的 IE 快捷方式'
$Dirs = @(
    'C:\ProgramData\Microsoft\Windows\Start Menu',
    "$env:APPDATA\Microsoft\Windows\Start Menu",
    "$env:USERPROFILE\Desktop",
    'C:\Users\Public\Desktop'
)
$Found = 0
foreach ($D in $Dirs) {
    foreach ($S in @(Get-ChildItem $D -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'Internet Explorer|iexplore' })) {
        $Found++
        Write-Host ('  ' + $S.FullName) -ForegroundColor Green
    }
}
if ($Found -eq 0) { Write-Host '  没有 IE 快捷方式' -ForegroundColor DarkGray }

Sec '4. 任务栏固定项'
$Pinned = "$env:APPDATA\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar"
if (Test-Path $Pinned) {
    foreach ($S in @(Get-ChildItem $Pinned -ErrorAction SilentlyContinue)) {
        Write-Host ('  ' + $S.Name) -ForegroundColor Green
    }
} else {
    Write-Host '  （没有固定的任务栏项目录）' -ForegroundColor DarkGray
}

Sec '5. 默认浏览器'
$H = Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice' -ErrorAction SilentlyContinue
$S2 = Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice' -ErrorAction SilentlyContinue
Write-Host ('  http  默认: ' + $H.ProgId)
Write-Host ('  https 默认: ' + $S2.ProgId)

Sec '6. 已安装的浏览器'
foreach ($B in @(
    'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
    'C:\Program Files\Internet Explorer\iexplore.exe',
    'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
    'C:\Program Files\Mozilla Firefox\firefox.exe'
)) {
    if (Test-Path $B) {
        Write-Host ('  [有] ' + $B + '   v' + (Get-Item $B).VersionInfo.FileVersion) -ForegroundColor Green
    }
}

Sec '7. explorer.exe（桌面外壳，不是浏览器）'
$E = Get-Process explorer -ErrorAction SilentlyContinue
if ($E) {
    Write-Host ('  正在运行: PID ' + ($E.Id -join ', '))
} else {
    Write-Host '  没在运行'
}
Write-Host ('  文件版本: ' + (Get-Item 'C:\Windows\explorer.exe').VersionInfo.FileVersion)
Write-Host '  ⚠ 它负责桌面、任务栏、文件管理器 —— 禁用会让桌面消失，系统基本没法用' -ForegroundColor Yellow

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
