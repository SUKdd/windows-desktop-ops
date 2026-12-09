# 只读：查 Windows 图形设置 + Edge 路径 + AMD 控制面板
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  能否给 Edge 指定独显（只读勘察）             #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Sec '1. Windows「图形设置」里已有的 GPU 偏好'
$Pref = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
if (Test-Path $Pref) {
    $Props = (Get-ItemProperty $Pref).PSObject.Properties
    $Count = 0
    foreach ($Item in $Props) {
        if ($Item.Name -notmatch '^PS') {
            $Count++
            Write-Host ('  ' + $Item.Name)
            Write-Host ('      = ' + $Item.Value) -ForegroundColor Green
        }
    }
    if ($Count -eq 0) { Write-Host '  （键存在但没有条目）' -ForegroundColor DarkGray }
} else {
    Write-Host '  （没有这个键 —— 从没用「图形设置」指定过 GPU）' -ForegroundColor DarkGray
}

Sec '2. Edge 主程序位置'
foreach ($Edge in @(
    'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
    'C:\Program Files\Microsoft\Edge\Application\msedge.exe'
)) {
    if (Test-Path $Edge) {
        Write-Host ('  [有] ' + $Edge)
        Write-Host ('       v' + (Get-Item $Edge).VersionInfo.FileVersion) -ForegroundColor Green
    }
}

Sec '3. AMD 控制面板'
foreach ($Dir in @('C:\Program Files\AMD\CCC2', 'C:\Program Files\AMD', 'C:\Program Files\ATI Technologies\ATI.ACE', 'C:\Program Files (x86)\ATI Technologies\ATI.ACE')) {
    if (Test-Path $Dir) {
        Write-Host ('  [有] ' + $Dir) -ForegroundColor Green
        Get-ChildItem $Dir -ErrorAction SilentlyContinue | Select-Object -First 8 | ForEach-Object {
            Write-Host ('        ' + $_.Name) -ForegroundColor DarkGray
        }
    }
}
foreach ($Exe in @(
    'C:\Program Files\AMD\CCC2\ccc.exe',
    'C:\Program Files (x86)\ATI Technologies\ATI.ACE\Core-Static\CCC.exe',
    'C:\Program Files\ATI Technologies\ATI.ACE\Core-Static\CCC.exe',
    'C:\Program Files\ATI Technologies\ATI.ACE\Core-Static\MOM.exe'
)) {
    if (Test-Path $Exe) { Write-Host ('  [可执行] ' + $Exe) -ForegroundColor Green }
}

Sec '4. PowerXpress 应用列表（当前内容）'
$Base = 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0'
foreach ($ListName in @('ProfiledAppList', 'ProfilelessAppList')) {
    $LP = Join-Path $Base $ListName
    Write-Host ('  ' + $ListName + ':')
    $Any = $false
    foreach ($It in @(Get-ChildItem $LP -ErrorAction SilentlyContinue)) {
        $Any = $true
        $Fp = (Get-ItemProperty $It.PSPath -Name Filepath -ErrorAction SilentlyContinue).Filepath
        $Ts = (Get-ItemProperty $It.PSPath -Name Timestamp -ErrorAction SilentlyContinue).Timestamp
        Write-Host ('      [' + $It.PSChildName + '] ' + $Fp + '   (Timestamp=' + $Ts + ')') -ForegroundColor DarkGray
    }
    if (-not $Any) { Write-Host '      （空）' -ForegroundColor DarkGray }
}

Sec '5. Px4.0 根键下还有什么'
foreach ($It in @(Get-ChildItem $Base -ErrorAction SilentlyContinue)) {
    Write-Host ('  [子键] ' + $It.PSChildName) -ForegroundColor DarkGray
}
foreach ($Item in (Get-ItemProperty $Base -ErrorAction SilentlyContinue).PSObject.Properties) {
    if ($Item.Name -notmatch '^PS') { Write-Host ('  ' + $Item.Name + ' = ' + $Item.Value) }
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
