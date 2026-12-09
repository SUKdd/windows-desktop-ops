# _gpu_keep_igfx.ps1 —— 把核显的驱动绑定强制保持为 Intel 的 igfx
#
# 背景：AMD 独显加载 amdkmdap（atikmpag.sys）时，DriverEntry 会把核显的
#       Enum\Service 改回 AMDKMDAP，并把 Intel 的 UMD 名字挤进 ...Save，
#       导致下一次开机会退回 78.5 秒的卡顿。
#
# 本脚本只做注册表写入（幂等）：
#   1) Enum\<核显>\Service  -> igfx
#   2) 把 ...Save 里的 Intel 原值恢复到 UserModeDriverName / OpenGLDriverName
# 不卸载设备、不重扫、不闪屏、不动独显。

$ErrorActionPreference = 'SilentlyContinue'

$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$enumKey    = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST
$classKey   = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
$logDir     = 'C:\更新改造\win10-tune\_logs'
$log        = Join-Path $logDir 'keep_igfx.log'

if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }

function Say([string]$s) {
    $line = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '  ' + $s
    try { Add-Content -Path $log -Value $line -Encoding UTF8 } catch {}
}

try {
    if (-not (Test-Path $enumKey)) { Say '核显 Enum 键不存在，跳过'; return }

    $changed = New-Object System.Collections.ArrayList

    # ---- 1. Enum\Service ----
    $cur = (Get-ItemProperty -Path $enumKey -Name 'Service').Service
    if ($cur -ne 'igfx') {
        Set-ItemProperty -Path $enumKey -Name 'Service' -Value 'igfx' -Type String
        [void]$changed.Add('Service: ' + $cur + ' -> igfx')
    }

    # ---- 2. 把 AMD 代理换掉的 UMD / OpenGL 名字从 ...Save 恢复回来 ----
    $pairs = @(
        @{ now = 'UserModeDriverName';    save = 'UserModeDriverNameSave' },
        @{ now = 'UserModeDriverNameWow'; save = 'UserModeDriverNameWoWSave' },
        @{ now = 'OpenGLDriverName';      save = 'OpenGLDriverNameSave' },
        @{ now = 'OpenGLDriverNameWow';   save = 'OpenGLDriverNameWoWSave' }
    )
    foreach ($p in $pairs) {
        $v = (Get-ItemProperty -Path $classKey -Name $p.save).($p.save)
        if ($v -and $v.Trim()) {
            Set-ItemProperty -Path $classKey -Name $p.now -Value $v -Type String
            Remove-ItemProperty -Path $classKey -Name $p.save -Force
            [void]$changed.Add($p.now + ' -> Intel 原值')
        }
    }

    if ($changed.Count -gt 0) {
        Say ('已修正 ' + $changed.Count + ' 处: ' + ($changed -join '; '))
    }
    # 没变化就不写日志，避免日志膨胀
} catch {
    Say ('异常: ' + $_.Exception.Message)
}
