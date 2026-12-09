#Requires -Version 5.1
<#
  看门狗：换 MAC 实验的兜底。
  由调度任务在实验开始前就排好，几分钟后自动跑一次：
    · 看到 keep 标记（实验成功）→ 什么都不做；
    · 看到 done 标记（实验自己收尾了）→ 什么都不做；
    · 都没有 → 认为实验卡住了（SSH 断了 / 脚本被杀），强制把 MAC 和 IP 都还原。
#>
$dir = 'C:\更新改造\win10-tune'
$logs = Join-Path $dir '_logs'
$log = Join-Path $logs 'campus_mac_try_latest.log'
$keep = Join-Path $logs 'campus_mac_keep.flag'
$done = Join-Path $logs 'campus_mac_done.flag'
$bakf = Join-Path $logs 'campus_mac_backup.json'

function Say([string]$m) {
	Add-Content -Path $log -Value ('[{0}] [看门狗] {1}' -f (Get-Date -Format 'HH:mm:ss'), $m) -Encoding UTF8
}

if (Test-Path $keep) { Say '有 keep 标记（实验成功），不回滚'; exit 0 }
if (Test-Path $done) { Say '实验已自行收尾，不回滚'; exit 0 }
if (-not (Test-Path $bakf)) { Say '没有备份文件，无法回滚'; exit 1 }

Say '实验没留标记 → 判定为卡住，强制回滚'
$bak = Get-Content $bakf -Raw | ConvertFrom-Json

Remove-ItemProperty -Path $bak.key -Name 'NetworkAddress' -ErrorAction SilentlyContinue
Say '已清掉 NetworkAddress'
Restart-NetAdapter -Name 'WLAN' -Confirm:$false -ErrorAction SilentlyContinue
Start-Sleep -Seconds 12
if ($bak.ssid) { netsh wlan connect name="$($bak.ssid)" ssid="$($bak.ssid)" | Out-Null }
Start-Sleep -Seconds 6
Remove-NetIPAddress -InterfaceAlias 'WLAN' -IPAddress $bak.ip -Confirm:$false -ErrorAction SilentlyContinue
Remove-NetRoute -InterfaceAlias 'WLAN' -DestinationPrefix '0.0.0.0/0' -Confirm:$false -ErrorAction SilentlyContinue
Set-NetIPInterface -InterfaceAlias 'WLAN' -Dhcp Enabled -ErrorAction SilentlyContinue
ipconfig /renew WLAN | Out-Null
Start-Sleep -Seconds 8
$ip = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'WLAN' -ErrorAction SilentlyContinue |
	Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1).IPAddress
Say ('回滚完成: MAC=' + (Get-NetAdapter -Name 'WLAN').MacAddress + '  IP=' + $ip)
exit 0
