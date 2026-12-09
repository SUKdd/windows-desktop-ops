# _gpu_keep_install.ps1 —— 注册"保持核显绑定为 igfx"的开机任务，并立即执行一次
#
#   安装：& _gpu_keep_install.ps1
#   卸载：& _gpu_keep_install.ps1 -Remove
#
# 任务名 WB_KeepIGfx，以 SYSTEM 身份运行，触发时机：
#   ① 开机后 30 秒
#   ② 每 15 分钟一次（自愈）
# 只写注册表，不动设备。

[CmdletBinding()]
param([switch]$Remove)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$TaskName = 'WB_KeepIGfx'
$Keeper   = 'C:\更新改造\win10-tune\_gpu_keep_igfx.ps1'

function Emit([string]$s = '') { Write-Output ([string]$s) }

if ($Remove) {
    Emit '--- 卸载 WB_KeepIGfx 任务 ---'
    try { Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue } catch {}
    try { Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue } catch {}
    Emit ('  任务是否还存在: ' + [bool](Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue))
    return
}

if (-not (Test-Path $Keeper)) { Emit ('  !! 找不到 ' + $Keeper); return }

Emit '--- 1. 先立刻执行一次（修正当前状态）---'
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Keeper
Emit ('  退出码 = ' + $LASTEXITCODE)

Emit ''
Emit '--- 2. 注册开机任务 ---'
$act  = New-ScheduledTaskAction -Execute 'powershell.exe' `
        -Argument ('-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $Keeper + '"')

$t1 = New-ScheduledTaskTrigger -AtStartup
try { $t1.Delay = 'PT30S' } catch { Emit ('  设置开机延迟失败（继续）: ' + $_.Exception.Message) }

$t2 = New-ScheduledTaskTrigger -Once -At (Get-Date) `
        -RepetitionInterval (New-TimeSpan -Minutes 15) `
        -RepetitionDuration (New-TimeSpan -Days 3650)

$prin = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$set  = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                                     -StartWhenAvailable -MultipleInstances IgnoreNew `
                                     -ExecutionTimeLimit (New-TimeSpan -Minutes 5)

Register-ScheduledTask -TaskName $TaskName -Action $act -Trigger $t1, $t2 `
                       -Principal $prin -Settings $set -Force | Out-Null
Emit '  已注册'

$info = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($info) {
    Emit ('  状态   : ' + $info.State)
    Emit ('  身份   : ' + $info.Principal.UserId + '  RunLevel=' + $info.Principal.RunLevel)
    Emit ('  触发器 : ' + $info.Triggers.Count + ' 个')
    foreach ($tr in $info.Triggers) {
        $kind = $tr.CimClass.CimClassName
        Emit ('    - ' + $kind + '  延迟=' + $tr.Delay + '  间隔=' + $tr.Repetition.Interval)
    }
}

Emit ''
Emit '--- 3. 确认绑定现状 ---'
$INTEL_INST = 'PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659&0&10'
$enumKey  = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $INTEL_INST
$classKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0001'
Emit ('  Enum\Service          = ' + (Get-ItemProperty $enumKey -Name Service -ErrorAction SilentlyContinue).Service + '   (期望 igfx)')
$c = Get-ItemProperty $classKey -ErrorAction SilentlyContinue
Emit ('  UserModeDriverName    = ' + $c.UserModeDriverName + '   (期望 igdumd64...)')
Emit ('    (...Save)           = ' + $c.UserModeDriverNameSave + '   (期望空)')
Emit ('  OpenGLDriverName      = ' + $c.OpenGLDriverName)

Emit ''
Emit '--- 4. 立即手动跑一次任务验证 ---'
try {
    Start-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 4
    $ir = Get-ScheduledTask -TaskName $TaskName | Get-ScheduledTaskInfo
    Emit ('  上次运行结果码 = ' + $ir.LastTaskResult + '  (0 = 成功)')
} catch { Emit ('  启动失败: ' + $_.Exception.Message) }

Emit ''
Emit '--- 5. 修正日志 ---'
$lg = 'C:\更新改造\win10-tune\_logs\keep_igfx.log'
if (Test-Path $lg) { Get-Content $lg -Tail 10 | ForEach-Object { Emit ('  ' + $_) } } else { Emit '  (还没有日志，说明无需修正)' }
