# 禁用 Internet Explorer（可逆）
$ErrorActionPreference = 'SilentlyContinue'
function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  禁用 Internet Explorer（可逆）               #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

$Feature = 'Internet-Explorer-Optional-amd64'

# ---------------------------------------------------------------- 1
Sec '1. 改前状态'
$Before = Get-WindowsOptionalFeature -Online -FeatureName $Feature
Write-Host ('  可选功能 ' + $Feature)
Write-Host ('  当前状态 : ' + $Before.State)
Write-Host ('  IE 主程序: ' + $(if (Test-Path 'C:\Program Files\Internet Explorer\iexplore.exe') { '存在' } else { '不存在' }))

# ---------------------------------------------------------------- 2
Sec '2. 备份'
$Stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$Bk = 'C:\更新改造\win10-tune\_backup\ie_' + $Stamp
New-Item -ItemType Directory -Force -Path $Bk | Out-Null
Write-Host ('  备份目录: ' + $Bk)

$Lnks = @()
foreach ($D in @('C:\ProgramData\Microsoft\Windows\Start Menu', "$env:APPDATA\Microsoft\Windows\Start Menu", "$env:USERPROFILE\Desktop", 'C:\Users\Public\Desktop')) {
    foreach ($S in @(Get-ChildItem $D -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'Internet Explorer|iexplore' })) {
        $Lnks += $S.FullName
        Copy-Item $S.FullName -Destination $Bk -Force -ErrorAction SilentlyContinue
    }
}
Write-Host ('  发现 IE 快捷方式 ' + $Lnks.Count + ' 个，已备份')
foreach ($L in $Lnks) { Write-Host ('      ' + $L) -ForegroundColor DarkGray }

$Undo = Join-Path $Bk 'UNDO_恢复IE.ps1'
$Sb = New-Object System.Text.StringBuilder
[void]$Sb.AppendLine('# 恢复 Internet Explorer（需要管理员，重启后生效）')
[void]$Sb.AppendLine('Enable-WindowsOptionalFeature -Online -FeatureName Internet-Explorer-Optional-amd64 -NoRestart')
[void]$Sb.AppendLine('Write-Host "已重新启用 IE，重启后生效。"')
[void]$Sb.AppendLine('# 快捷方式备份在同目录，需要的话手动复制回:')
[void]$Sb.AppendLine('#   C:\Users\SKDD\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Accessories\')
[System.IO.File]::WriteAllText($Undo, $Sb.ToString(), (New-Object System.Text.UTF8Encoding($true)))
Write-Host ('  恢复脚本: ' + $Undo)

# ---------------------------------------------------------------- 3
Sec '3. 禁用 IE 可选功能'
$Ok = $false
try {
    $Res = Disable-WindowsOptionalFeature -Online -FeatureName $Feature -NoRestart -ErrorAction Stop
    $Ok = $true
    Write-Host ('  [成功] RestartNeeded = ' + $Res.RestartNeeded) -ForegroundColor Green
} catch {
    Write-Host ('  [失败] ' + $_.Exception.Message) -ForegroundColor Red
}

# ---------------------------------------------------------------- 4
Sec '4. 把开始菜单的 IE 图标移到回收站（可恢复）'
$Moved = 0
foreach ($L in $Lnks) {
    if (Test-Path $L) {
        try {
            Add-Type -AssemblyName Microsoft.VisualBasic -ErrorAction SilentlyContinue
            [Microsoft.VisualBasic.FileIO.FileSystem]::DeleteFile(
                $L,
                [Microsoft.VisualBasic.FileIO.UIOption]::OnlyErrorDialogs,
                [Microsoft.VisualBasic.FileIO.RecycleOption]::SendToRecycleBin)
            if (Test-Path $L) {
                Write-Host ('  [没删掉] ' + $L) -ForegroundColor Yellow
            } else {
                $Moved++
                Write-Host ('  [已移入回收站] ' + $L) -ForegroundColor Green
            }
        } catch {
            Write-Host ('  [失败] ' + $L + '  ' + $_.Exception.Message) -ForegroundColor Red
        }
    }
}
if ($Lnks.Count -eq 0) { Write-Host '  （没有需要清理的快捷方式）' -ForegroundColor DarkGray }
Write-Host ('  共清理 ' + $Moved + ' 个')

# ---------------------------------------------------------------- 5
Sec '5. 改后状态'
$After = Get-WindowsOptionalFeature -Online -FeatureName $Feature
Write-Host ('  可选功能状态 : ' + $After.State)
Write-Host ('  IE 主程序文件: ' + $(if (Test-Path 'C:\Program Files\Internet Explorer\iexplore.exe') { '仍在（系统文件，正常）' } else { '已移除' }))

$Left = @()
foreach ($D in @('C:\ProgramData\Microsoft\Windows\Start Menu', "$env:APPDATA\Microsoft\Windows\Start Menu", "$env:USERPROFILE\Desktop", 'C:\Users\Public\Desktop')) {
    foreach ($S in @(Get-ChildItem $D -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'Internet Explorer|iexplore' })) {
        $Left += $S.FullName
    }
}
if ($Left.Count -eq 0) {
    Write-Host '  开始菜单/桌面: 已经没有 IE 入口了' -ForegroundColor Green
} else {
    foreach ($L in $Left) { Write-Host ('  还剩: ' + $L) -ForegroundColor Yellow }
}

Sec '6. 确认 Edge 不受影响'
$Edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'
if (Test-Path $Edge) {
    Write-Host ('  [正常] Edge 仍在: v' + (Get-Item $Edge).VersionInfo.FileVersion) -ForegroundColor Green
}
$H = Get-ItemProperty 'HKCU:\SOFTWARE\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice' -ErrorAction SilentlyContinue
Write-Host ('  默认浏览器 http: ' + $H.ProgId)

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  完成（重启后完全生效）                       #' -ForegroundColor Yellow
Write-Host ('#  恢复: 运行 ' + $Undo) -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
