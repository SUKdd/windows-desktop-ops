# 只读：读 AMD PowerXpress 的应用配置（哪些程序被指定用独显）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  PowerXpress 应用配置（只读）                 #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow

$Base = 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress\Px4.0'

function Dump($Path, $Title) {
    Sec $Title
    if (-not (Test-Path $Path)) { Write-Host '  （路径不存在）' -ForegroundColor DarkGray; return }
    $Own = (Get-ItemProperty $Path -ErrorAction SilentlyContinue).PSObject.Properties
    $HasOwn = $false
    foreach ($Pr in $Own) {
        if ($Pr.Name -notmatch '^PS') {
            Write-Host ('  ' + $Pr.Name + ' = ' + $Pr.Value)
            $HasOwn = $true
        }
    }
    $Kids = @(Get-ChildItem $Path -ErrorAction SilentlyContinue)
    if ($Kids.Count -eq 0 -and -not $HasOwn) { Write-Host '  （空）' -ForegroundColor DarkGray }
    foreach ($Item in $Kids) {
        Write-Host ''
        Write-Host ('  --- 条目 ' + $Item.PSChildName + ' ---') -ForegroundColor Green
        foreach ($Pr in (Get-ItemProperty $Item.PSPath -ErrorAction SilentlyContinue).PSObject.Properties) {
            if ($Pr.Name -notmatch '^PS') { Write-Host ('      ' + $Pr.Name + ' = ' + $Pr.Value) }
        }
    }
}

Dump $Base '1. PowerXpress Px4.0 全局设置'
Dump (Join-Path $Base 'ProfiledAppList')   '2. ProfiledAppList —— 已指定显卡偏好的应用'
Dump (Join-Path $Base 'ProfilelessAppList') '3. ProfilelessAppList —— 未指定、走默认的应用'
Dump 'HKCU:\Software\ATI\ACE\Settings\Graphics\PowerXpress' '4. PowerXpress 根键'

Write-Host ''
Write-Host '===== 完成 =====' -ForegroundColor Yellow
