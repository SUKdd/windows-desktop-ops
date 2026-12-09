# 把动画 / 视觉效果压到最低（"调整为最佳性能"）
# 改前存档 -> 应用 -> 广播 -> 复核 -> 生成回滚脚本
$ErrorActionPreference = 'SilentlyContinue'

function Sec($t) { Write-Host ''; Write-Host ('===== ' + $t + ' =====') -ForegroundColor Cyan }
function KV($k, $v) { Write-Host ('  ' + $k.PadRight(42) + ' : ' + $v) }

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  动画/视觉效果 -> 压到最低                    #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

# ---------------------------------------------------------------- 要改的项
# type: D = DWord, S = String, B = Binary
$items = @(
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects'; n = 'VisualFXSetting';      t = 'D'; v = 3;                              d = '性能选项 = 调整为最佳性能' }
    @{ p = 'HKCU:\Control Panel\Desktop\WindowMetrics';                            n = 'MinAnimate';            t = 'S'; v = '0';                            d = '窗口最大化/最小化动画 关闭' }
    @{ p = 'HKCU:\Control Panel\Desktop';                                          n = 'UserPreferencesMask';   t = 'B'; v = ([byte[]](0x90, 0x12, 0x03, 0x80, 0x10, 0x00, 0x00, 0x00)); d = '界面效果总开关 = 最佳性能' }
    @{ p = 'HKCU:\Control Panel\Desktop';                                          n = 'DragFullWindows';       t = 'S'; v = '0';                            d = '拖动时显示窗口内容 关闭' }
    @{ p = 'HKCU:\Control Panel\Desktop';                                          n = 'MenuShowDelay';         t = 'S'; v = '0';                            d = '菜单弹出延迟 = 0' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'TaskbarAnimations';     t = 'D'; v = 0;                              d = '任务栏动画 关闭' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ListviewAlphaSelect';   t = 'D'; v = 0;                              d = '列表半透明选中框 关闭' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ListviewShadow';        t = 'D'; v = 0;                              d = '列表项阴影 关闭' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ExtendedUIHoverTime';   t = 'D'; v = 1;                              d = '悬停弹出延迟 = 1ms' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ThumbnailLivePreviewHoverTime'; t = 'D'; v = 0;                       d = '缩略图预览延迟 = 0' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ShowSyncProviderNotifications'; t = 'D'; v = 0;                        d = '资源管理器同步通知 关闭' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize';   n = 'EnableTransparency';    t = 'D'; v = 0;                              d = '透明效果 关闭' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\DWM';                                 n = 'EnableAeroPeek';        t = 'D'; v = 0;                              d = 'Aero Peek 关闭' }
    @{ p = 'HKCU:\Software\Microsoft\Windows\DWM';                                 n = 'AlwaysHibernateThumbnails'; t = 'D'; v = 0;                          d = '缩略图常驻内存 关闭' }
)

function Read-Item($it) {
    $cur = (Get-ItemProperty -Path $it.p -Name $it.n -ErrorAction SilentlyContinue).($it.n)
    if ($null -eq $cur) { return '(未设置)' }
    if ($cur -is [byte[]]) { return (($cur | ForEach-Object { $_.ToString('X2') }) -join ' ') }
    return $cur.ToString()
}

# ---------------------------------------------------------------- 1 快照
Sec '1. 改前快照'
foreach ($it in $items) { KV $it.d (Read-Item $it) }

# ---------------------------------------------------------------- 2 备份
Sec '2. 备份（导出注册表 + 生成回滚脚本）'
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$bk = 'C:\更新改造\win10-tune\_backup\visual_' + $stamp
New-Item -ItemType Directory -Force -Path $bk | Out-Null
KV '备份目录' $bk

$keys = @(
    @{ f = '01_desktop.reg';        k = 'HKCU\Control Panel\Desktop' },
    @{ f = '02_winmetrics.reg';     k = 'HKCU\Control Panel\Desktop\WindowMetrics' },
    @{ f = '03_explorer_adv.reg';   k = 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Advanced' },
    @{ f = '04_visualfx.reg';       k = 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects' },
    @{ f = '05_personalize.reg';    k = 'HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Themes\Personalize' },
    @{ f = '06_dwm.reg';            k = 'HKCU\SOFTWARE\Microsoft\Windows\DWM' }
)
foreach ($k in $keys) {
    $out = & reg.exe export $k.k (Join-Path $bk $k.f) /y 2>&1
    $good = Test-Path (Join-Path $bk $k.f)
    Write-Host ('  ' + $(if ($good) { '[OK]  ' } else { '[失败]' }) + ' ' + $k.f) -ForegroundColor $(if ($good) { 'Green' } else { 'Red' })
}

# 生成回滚脚本
$undo = Join-Path $bk 'UNDO_还原视觉效果.ps1'
$sb = New-Object System.Text.StringBuilder
[void]$sb.AppendLine('# 还原视觉效果到改前状态（双击运行 / 或 -File 调用）')
[void]$sb.AppendLine('$here = Split-Path -Parent $MyInvocation.MyCommand.Path')
[void]$sb.AppendLine('Get-ChildItem $here -Filter *.reg | Sort-Object Name | ForEach-Object {')
[void]$sb.AppendLine('    Write-Host ("导入 " + $_.Name)')
[void]$sb.AppendLine('    & reg.exe import $_.FullName')
[void]$sb.AppendLine('}')
[void]$sb.AppendLine('Write-Host "已还原。注销或重启后完全生效。"')
[System.IO.File]::WriteAllText($undo, $sb.ToString(), (New-Object System.Text.UTF8Encoding($true)))
KV '回滚脚本' $undo

# ---------------------------------------------------------------- 3 应用
Sec '3. 应用（逐项）'
$changed = 0
foreach ($it in $items) {
    if (-not (Test-Path $it.p)) { New-Item -ItemType Directory -Force -Path $it.p | Out-Null }
    $before = Read-Item $it
    switch ($it.t) {
        'D' { Set-ItemProperty -Path $it.p -Name $it.n -Value $it.v -Type DWord }
        'S' { Set-ItemProperty -Path $it.p -Name $it.n -Value $it.v -Type String }
        'B' { Set-ItemProperty -Path $it.p -Name $it.n -Value $it.v -Type Binary }
    }
    $after = Read-Item $it
    $mark = if ($before -eq $after) { '[已是最优]' } else { '[已修改]  ' }
    $col = if ($before -eq $after) { 'DarkGray' } else { 'Green' }
    if ($before -ne $after) { $changed++ }
    Write-Host ('  ' + $mark + ' ' + $it.d) -ForegroundColor $col
    if ($before -ne $after) { Write-Host ('              ' + $before + '  ->  ' + $after) -ForegroundColor DarkGray }
}
KV '实际改动项数' $changed

# ---------------------------------------------------------------- 4 广播
Sec '4. 通知系统（广播 WM_SETTINGCHANGE）'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public class WbBroadcast {
    [DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
    public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam,
        string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);
}
'@ -ErrorAction SilentlyContinue
$r = [UIntPtr]::Zero
$ok = [WbBroadcast]::SendMessageTimeout([IntPtr]0xffff, 0x001A, [UIntPtr]::Zero, 'ImmersiveColorSet', 2, 3000, [ref]$r)
KV '广播结果' ($(if ($ok -ne [IntPtr]::Zero) { '已发送' } else { '发送失败（不影响，重启后生效）' }))

# ---------------------------------------------------------------- 5 复核
Sec '5. 改后复核'
foreach ($it in $items) { KV $it.d (Read-Item $it) }

# ---------------------------------------------------------------- 6 重启资源管理器
Sec '6. 重启资源管理器（让任务栏/资源管理器相关项立刻生效）'
$e = Get-Process explorer -ErrorAction SilentlyContinue
if ($e) {
    KV 'explorer PID' ($e.Id -join ', ')
    Stop-Process -Name explorer -Force -ErrorAction SilentlyContinue
    Start-Sleep -Seconds 4
    $e2 = Get-Process explorer -ErrorAction SilentlyContinue
    if ($e2) { KV '已重启，新 PID' ($e2.Id -join ', ') } else { Write-Host '  没自动起来，手动拉一个' -ForegroundColor Yellow; Start-Process explorer.exe }
} else { Write-Host '  explorer 没在跑（跳过）' }

Write-Host ''
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  完成                                        #' -ForegroundColor Yellow
Write-Host ('#  回滚：运行 ' + $undo) -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
