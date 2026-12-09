# 只读复核：动画 / 视觉效果是否处于「最佳性能」档
# 不写任何东西，随时可跑。用法： -File _verify_visual.ps1
$ErrorActionPreference = 'SilentlyContinue'

Write-Host '##############################################' -ForegroundColor Yellow
Write-Host '#  动画/视觉效果 —— 复核（只读）                #' -ForegroundColor Yellow
Write-Host '##############################################' -ForegroundColor Yellow
Write-Host ('时间: ' + (Get-Date).ToString('yyyy-MM-dd HH:mm:ss'))

$items = @(
    @{ d = '性能选项 = 最佳性能';            p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects'; n = 'VisualFXSetting';               want = '3' }
    @{ d = '窗口最大/最小化动画 关';          p = 'HKCU:\Control Panel\Desktop\WindowMetrics';                            n = 'MinAnimate';                    want = '0' }
    @{ d = '界面效果总开关 = 最佳性能';        p = 'HKCU:\Control Panel\Desktop';                                          n = 'UserPreferencesMask';           want = '90 12 03 80 10 00 00 00' }
    @{ d = '拖动显示窗口内容 关';             p = 'HKCU:\Control Panel\Desktop';                                          n = 'DragFullWindows';               want = '0' }
    @{ d = '菜单弹出延迟 = 0';               p = 'HKCU:\Control Panel\Desktop';                                          n = 'MenuShowDelay';                 want = '0' }
    @{ d = '任务栏动画 关';                  p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'TaskbarAnimations';             want = '0' }
    @{ d = '列表半透明选中框 关';             p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ListviewAlphaSelect';           want = '0' }
    @{ d = '列表项阴影 关';                  p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ListviewShadow';                want = '0' }
    @{ d = '悬停弹出延迟 = 1ms';             p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ExtendedUIHoverTime';           want = '1' }
    @{ d = '缩略图预览延迟 = 0';              p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ThumbnailLivePreviewHoverTime'; want = '0' }
    @{ d = '资源管理器同步通知 关';            p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced';    n = 'ShowSyncProviderNotifications'; want = '0' }
    @{ d = '透明效果 关';                    p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize';   n = 'EnableTransparency';            want = '0' }
    @{ d = 'Aero Peek 关';                  p = 'HKCU:\Software\Microsoft\Windows\DWM';                                 n = 'EnableAeroPeek';                want = '0' }
    @{ d = '缩略图常驻内存 关';               p = 'HKCU:\Software\Microsoft\Windows\DWM';                                 n = 'AlwaysHibernateThumbnails';     want = '0' }
)

function Read-Item($it) {
    $cur = (Get-ItemProperty -Path $it.p -Name $it.n -ErrorAction SilentlyContinue).($it.n)
    if ($null -eq $cur) { return '(未设置)' }
    if ($cur -is [byte[]]) { return (($cur | ForEach-Object { $_.ToString('X2') }) -join ' ') }
    return $cur.ToString()
}

$pass = 0; $fail = 0
foreach ($it in $items) {
    $got = Read-Item $it
    if ($got -eq $it.want) {
        $pass++
        Write-Host ('  [达标] ' + $it.d.PadRight(26) + ' = ' + $got) -ForegroundColor Green
    } else {
        $fail++
        Write-Host ('  [未达标] ' + $it.d.PadRight(26) + ' 当前=' + $got + '  期望=' + $it.want) -ForegroundColor Red
    }
}

Write-Host ''
Write-Host ('  合计: 达标 ' + $pass + ' / ' + ($pass + $fail)) -ForegroundColor $(if ($fail -eq 0) { 'Green' } else { 'Yellow' })

# 桌面健康
Write-Host ''
Write-Host '--- 桌面进程 ---' -ForegroundColor Cyan
$e = Get-Process explorer -ErrorAction SilentlyContinue
if ($e) { Write-Host ('  explorer PID ' + ($e.Id -join ', ') + '  会话 ' + ($e.SessionId -join ', ')) }
else { Write-Host '  explorer 没在跑！' -ForegroundColor Red }

Write-Host ''
Write-Host '--- 内存 ---' -ForegroundColor Cyan
$os = Get-CimInstance Win32_OperatingSystem
Write-Host ('  可用 ' + [math]::Round($os.FreePhysicalMemory / 1MB, 2) + ' GB / 共 ' + [math]::Round($os.TotalVisibleMemorySize / 1MB, 2) + ' GB')

Write-Host ''
Write-Host '----- WB-RESULT-BEGIN -----'
Write-Host ('pass=' + $pass)
Write-Host ('fail=' + $fail)
Write-Host '----- WB-RESULT-END -----'
