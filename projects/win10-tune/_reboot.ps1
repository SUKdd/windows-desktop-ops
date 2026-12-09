# _reboot.ps1 —— 显卡驱动换绑后重启（30 秒延迟，给用户一个中止的机会）
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

Write-Output '--- 记录重启前最后一次开机基线 ---'
try {
    $ev = Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-Diagnostics-Performance/Operational'; Id = 100 } -MaxEvents 1 -ErrorAction Stop
    [xml]$x = $ev.ToXml()
    $d = @{}
    foreach ($n in $x.Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
    Write-Output ('  上次开机: ' + $ev.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') +
                  '  BootTime=' + $d['BootTime'] + '  S1Init=' + $d['Session1InitDuration'])
} catch { Write-Output ('  读取失败: ' + $_.Exception.Message) }

Write-Output ''
Write-Output '--- 30 秒后重启 ---'
Write-Output '  取消方法：在机器上跑  shutdown /a'
& shutdown.exe /r /t 30 /c "WorkBuddy: 显卡驱动已修复，30 秒后重启以完成切换" /f
Write-Output ('  shutdown 退出码 = ' + $LASTEXITCODE)
