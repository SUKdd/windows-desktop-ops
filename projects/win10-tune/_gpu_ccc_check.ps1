# 只读：AMD CCC 安装情况 + 可切换显卡应用配置
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  AMD 控制面板与可切换显卡配置（只读）         #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

Sec '1. ATI/AMD 用户级注册表（PX 应用配置常在这里）'
foreach ($R in @('HKCU:\Software\ATI', 'HKCU:\Software\AMD', 'HKCU:\Software\ATI Technologies')) {
    if (Test-Path $R) {
        Write-Host ('  [有] ' + $R) -ForegroundColor Green
        Get-ChildItem $R -Recurse -Depth 2 -ErrorAction SilentlyContinue | Select-Object -First 30 | ForEach-Object {
            Write-Host ('      ' + $_.Name) -ForegroundColor DarkGray
        }
    } else {
        Write-Host ('  [无] ' + $R) -ForegroundColor DarkGray
    }
}

Sec '2. ATI Technologies\CBT 的内容'
$Cbt = 'HKLM:\SOFTWARE\ATI Technologies\CBT'
if (Test-Path $Cbt) {
    Get-ChildItem $Cbt -Recurse -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ('  [子键] ' + $_.Name) }
    $Props = (Get-ItemProperty $Cbt -ErrorAction SilentlyContinue).PSObject.Properties
    foreach ($Pr in $Props) {
        if ($Pr.Name -notmatch '^PS') { Write-Host ('  ' + $Pr.Name + ' = ' + $Pr.Value) }
    }
} else {
    Write-Host '  [无]' -ForegroundColor DarkGray
}

Sec '3. AMD / ATI 安装目录'
foreach ($P in @('C:\Program Files\ATI Technologies', 'C:\Program Files (x86)\ATI Technologies', 'C:\Program Files\AMD', 'C:\Program Files (x86)\AMD')) {
    if (Test-Path $P) {
        Write-Host ('  [有] ' + $P) -ForegroundColor Green
        Get-ChildItem $P -ErrorAction SilentlyContinue | Select-Object -First 15 | ForEach-Object {
            Write-Host ('      ' + $_.Name) -ForegroundColor DarkGray
        }
    } else {
        Write-Host ('  [无] ' + $P) -ForegroundColor DarkGray
    }
}

Sec '4. AMD/ATI 服务与进程'
foreach ($S in @(Get-Service | Where-Object { $_.Name -match 'AMD|ATI' })) {
    Write-Host ('  [服务] ' + $S.Name.PadRight(34) + ' = ' + $S.Status)
}
foreach ($P in @(Get-Process | Where-Object { $_.Name -match 'CLI|ccc|MOM|atiesrxx|atieclxx' })) {
    Write-Host ('  [进程] ' + $P.Name + '  (PID ' + $P.Id + ')') -ForegroundColor Green
}

Sec '5. 已安装程序里的 AMD / ATI 条目'
foreach ($U in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall')) {
    foreach ($Item in @(Get-ChildItem $U -ErrorAction SilentlyContinue)) {
        $Name = (Get-ItemProperty $Item.PSPath -Name DisplayName -ErrorAction SilentlyContinue).DisplayName
        if ($Name -match 'AMD|ATI|Catalyst|Radeon') {
            Write-Host ('  ' + $Name) -ForegroundColor Green
        }
    }
}

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
