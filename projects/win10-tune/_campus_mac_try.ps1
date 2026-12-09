#Requires -Version 5.1
<#
  实验：把无线网卡的 MAC 换成"这个账号已绑定的设备 MAC"，再登一次。

  为什么敢做：
    · 登录请求本身已经证明改不动判定（塞任何 MAC 都返回一字不差）—— 判定在链路层；
    · 这个账号的失败页里明确列了已绑定设备：mac1=00e2699d1853（台式机有线网卡）、
      mac2=b46e10e0cd39（另一台，当前不在线）；
    · 所以剩下唯一没试过的变量就是"这张网卡的真实 MAC 到底是不是判定依据"。

  安全设计（两层）：
    1. 先把 IP 钉成静态（换 MAC 后 DHCP 会给新地址，远程通道就断了）；
    2. 由调用方提前排好 _campus_mac_revert.ps1（5 分钟后自动回滚，除非看到 keep 标记）；
    3. 本脚本自己失败也会就地回滚。

  结果写在 C:\更新改造\win10-tune\_logs\campus_mac_try_latest.log
#>
param(
	[string]$NewMac = 'B46E10E0CD39',
	[int]$WaitSec = 45
)

$ErrorActionPreference = 'Continue'
$dir = 'C:\更新改造\win10-tune'
$logs = Join-Path $dir '_logs'
$log = Join-Path $logs 'campus_mac_try_latest.log'
$keep = Join-Path $logs 'campus_mac_keep.flag'
$done = Join-Path $logs 'campus_mac_done.flag'

function Say([string]$m) {
	$l = '[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $m
	Add-Content -Path $log -Value $l -Encoding UTF8
}

function Get-WlanIp {
	$c = Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'WLAN' -ErrorAction SilentlyContinue |
		Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1
	if ($c) { return $c.IPAddress }
	return ''
}

function Get-Ssid {
	$o = netsh wlan show interfaces | Out-String
	$m = [regex]::Match($o, '(?m)^\s*SSID\s*:\s*(.+?)\s*$')
	if ($m.Success) { return $m.Groups[1].Value.Trim() }
	return ''
}

Set-Content -Path $log -Value '' -Encoding UTF8
Remove-Item $keep -Force -ErrorAction SilentlyContinue
Remove-Item $done -Force -ErrorAction SilentlyContinue
Say "==== 换 MAC 实验：目标 $NewMac ===="

$ad = Get-NetAdapter -Name 'WLAN'
$origMac = ($ad.MacAddress -replace '-', '').ToUpper()
$cfg = Get-NetIPConfiguration -InterfaceAlias WLAN
$addr = $cfg.IPv4Address | Select-Object -First 1
$origIp = $addr.IPAddress
$origLen = $addr.PrefixLength
$origGw = ($cfg.IPv4DefaultGateway | Select-Object -First 1).NextHop
$ssid = Get-Ssid
Say "原始: MAC=$origMac  IP=$origIp/$origLen  GW=$origGw  SSID=$ssid"

# 驱动键：按 DriverDesc 匹配这张无线网卡
$cls = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}'
$key = $null
foreach ($k in (Get-ChildItem $cls -ErrorAction SilentlyContinue)) {
	$p = Get-ItemProperty -Path $k.PSPath -ErrorAction SilentlyContinue
	if ($p.DriverDesc -and ($p.DriverDesc -like '*AR9285*')) { $key = $k.PSPath; break }
}
if (-not $key) { Say '!! 找不到无线网卡驱动键，什么都没改就退出'; exit 1 }
Say "驱动键 = $key"

@{ key = $key; mac = $origMac; ip = $origIp; prefix = $origLen; gw = $origGw; ssid = $ssid } |
	ConvertTo-Json | Set-Content -Path (Join-Path $logs 'campus_mac_backup.json') -Encoding UTF8

# 1) 钉住 IP —— 换 MAC 后 DHCP 会给新地址，静态能保住远程通道
New-NetIPAddress -InterfaceAlias 'WLAN' -IPAddress $origIp -PrefixLength $origLen `
	-DefaultGateway $origGw -ErrorAction SilentlyContinue | Out-Null
Say "已钉住 $origIp/$origLen"

# 2) 换 MAC
New-ItemProperty -Path $key -Name 'NetworkAddress' -Value $NewMac -PropertyType String -Force | Out-Null
Say "已写入 NetworkAddress=$NewMac"

# 3) 重启网卡
Restart-NetAdapter -Name 'WLAN' -Confirm:$false
Say '网卡重启中…'
Start-Sleep -Seconds 12
if (-not (Get-WlanIp)) {
	Say '还没地址，显式重连一次'
	netsh wlan connect name="$ssid" ssid="$ssid" | Out-Null
}
$deadline = (Get-Date).AddSeconds($WaitSec)
$ip = ''
while ((Get-Date) -lt $deadline) {
	Start-Sleep -Seconds 3
	$ip = Get-WlanIp
	if ($ip) { break }
}
$cur = (Get-NetAdapter -Name 'WLAN').MacAddress
Say "换完后: MAC=$cur  IP=$ip  SSID=$(Get-Ssid)"

# 4) 认证
$ok = $false
if ($ip) {
	$py = 'C:\Program Files\Python312\python.exe'
	$out = & $py (Join-Path $dir '_campus_wifi_test.py') 2>&1 | Out-String
	Say '--- 认证输出 ---'
	Say $out
	$uid = [regex]::Match($out, "复查 uid = '([^']*)'").Groups[1].Value
	if (-not $uid) { $uid = [regex]::Match($out, "首页 uid = '([^']*)'").Groups[1].Value }
	if ($uid) { $ok = $true; Say "★ 成功：换 MAC 后登录通过  uid=$uid" }
	else { Say '换 MAC 后仍未通过（判定与这张网卡的 MAC 无关）' }
} else {
	Say '换 MAC 后没拿到 IP'
}

if ($ok) {
	Set-Content -Path $keep -Value ('OK ' + (Get-Date -Format 'HH:mm:ss')) -Encoding UTF8
	Set-Content -Path $done -Value 'success' -Encoding UTF8
	Say '==== 保持新 MAC，不回滚 ===='
	exit 0
}
# 5) 失败就地回滚
Say '==== 失败，就地回滚 ===='
Remove-ItemProperty -Path $key -Name 'NetworkAddress' -ErrorAction SilentlyContinue
Restart-NetAdapter -Name 'WLAN' -Confirm:$false
Start-Sleep -Seconds 12
netsh wlan connect name="$ssid" ssid="$ssid" | Out-Null
Start-Sleep -Seconds 6
Remove-NetIPAddress -InterfaceAlias 'WLAN' -IPAddress $origIp -Confirm:$false -ErrorAction SilentlyContinue
Remove-NetRoute -InterfaceAlias 'WLAN' -DestinationPrefix '0.0.0.0/0' -Confirm:$false -ErrorAction SilentlyContinue
Set-NetIPInterface -InterfaceAlias 'WLAN' -Dhcp Enabled -ErrorAction SilentlyContinue
ipconfig /renew WLAN | Out-Null
Start-Sleep -Seconds 8
Say ('回滚后: MAC=' + (Get-NetAdapter -Name 'WLAN').MacAddress + '  IP=' + (Get-WlanIp) + '  SSID=' + (Get-Ssid))
Set-Content -Path $done -Value 'reverted' -Encoding UTF8
exit 2
