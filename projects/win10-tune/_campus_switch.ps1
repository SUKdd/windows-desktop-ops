#Requires -Version 5.1
<#
  切到指定 WiFi 并完成校园网认证；失败自动切回原来的 WiFi。

  为什么要写成"自动切回"：
    这台笔记本的 SSH 通道就走 WLAN。一旦切到一个登不上网的 SSID，
    远程这边就彻底失联了 —— 所以必须让脚本自己兜底，不能靠远程干预。

  用法（在本机 win10-tune 目录）：
    python ssh_remote.py --psfile "C:\更新改造\win10-tune\_campus_switch.ps1" --args='-Ssid CUSTE -Key 密码'
    python ssh_remote.py --psfile "C:\更新改造\win10-tune\_campus_switch.ps1" --args='-Ssid CUSTE -Key 密码 -NoRevert'

  结果写在 C:\更新改造\win10-tune\_logs\campus_switch_latest.log
#>
param(
	[Parameter(Mandatory = $true)][string]$Ssid,
	[Parameter(Mandatory = $true)][string]$Key,
	[int]$WaitSec = 45,
	[switch]$NoRevert
)

$ErrorActionPreference = 'Continue'
$dir = 'C:\更新改造\win10-tune'
$logs = Join-Path $dir '_logs'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$log = Join-Path $logs 'campus_switch_latest.log'

function Say([string]$m) {
	$line = '[{0}] {1}' -f (Get-Date -Format 'HH:mm:ss'), $m
	Add-Content -Path $log -Value $line -Encoding UTF8
	Write-Output $line
}

function Get-Ssid {
	$o = netsh wlan show interfaces | Out-String
	$m = [regex]::Match($o, '(?m)^\s*SSID\s*:\s*(.+?)\s*$')
	if ($m.Success) { return $m.Groups[1].Value.Trim() }
	return ''
}

function Get-WlanIp {
	$c = Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'WLAN' -ErrorAction SilentlyContinue |
		Where-Object { $_.IPAddress -notlike '169.254.*' } | Select-Object -First 1
	if ($c) { return $c.IPAddress }
	return ''
}

Set-Content -Path $log -Value '' -Encoding UTF8
Say "==== 目标 SSID: $Ssid ===="

$orig = Get-Ssid
$origIp = Get-WlanIp
Say "当前 SSID: $orig   IP: $origIp"
if ($orig -eq $Ssid) { Say '已经在这个 SSID 上，直接测认证' }

# ---- 1. 写入 WiFi 配置（PSK 只落在本机临时文件，用完即删）----
$xml = @"
<?xml version="1.0"?>
<WLANProfile xmlns="http://www.microsoft.com/networking/WLAN/profile/v1">
	<name>$Ssid</name>
	<SSIDConfig><SSID><name>$Ssid</name></SSID></SSIDConfig>
	<connectionType>ESS</connectionType>
	<connectionMode>manual</connectionMode>
	<MSM><security>
		<authEncryption><authentication>WPA2PSK</authentication><encryption>AES</encryption><useOneX>false</useOneX></authEncryption>
		<sharedKey><keyType>passPhrase</keyType><protected>false</protected><keyMaterial>$Key</keyMaterial></sharedKey>
	</security></MSM>
</WLANProfile>
"@
$tmp = Join-Path $env:TEMP ('wlan_' + $Ssid + '.xml')
[IO.File]::WriteAllText($tmp, $xml, (New-Object System.Text.UTF8Encoding($true)))

$add = netsh wlan add profile filename="$tmp" user=all 2>&1 | Out-String
Say ('add profile: ' + ($add -replace '\s+', ' ').Trim())
Remove-Item $tmp -Force -ErrorAction SilentlyContinue

# ---- 2. 连接并等 IP ----
$conn = netsh wlan connect name="$Ssid" ssid="$Ssid" 2>&1 | Out-String
Say ('connect: ' + ($conn -replace '\s+', ' ').Trim())

$deadline = (Get-Date).AddSeconds($WaitSec)
$ip = ''
while ((Get-Date) -lt $deadline) {
	Start-Sleep -Seconds 3
	$ip = Get-WlanIp
	if ($ip) { break }
}
Say "新 IP: $ip"
if (-not $ip) {
	Say '拿不到 IP —— 可能密码错了 / 信号不行 / DHCP 没给'
	if (-not $NoRevert -and $orig) {
		netsh wlan connect name="$orig" ssid="$orig" | Out-Null
		Start-Sleep -Seconds 8
		Say "已切回 $orig （IP: $(Get-WlanIp)）"
	}
	exit 1
}

# ---- 3. 跑认证 ----
$py = 'C:\Program Files\Python312\python.exe'
$script = Join-Path $dir '_campus_wifi_test.py'
$out = & $py $script 2>&1 | Out-String
Say '--- 认证脚本输出 ---'
Say $out
$uid = [regex]::Match($out, "复查 uid = '([^']*)'").Groups[1].Value
if (-not $uid) { $uid = [regex]::Match($out, "首页 uid = '([^']*)'").Groups[1].Value }

if ($uid) {
	Say "==== 成功：这台设备已在线 ===="
	Say "SSID=$Ssid  IP=$ip  uid=$uid"
	exit 0
}

Say '==== 认证未通过 ===='
if (-not $NoRevert -and $orig) {
	netsh wlan connect name="$orig" ssid="$orig" | Out-Null
	Start-Sleep -Seconds 8
	Say "已切回 $orig （IP: $(Get-WlanIp)）"
}
exit 2
