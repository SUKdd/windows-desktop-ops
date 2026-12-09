$ErrorActionPreference = 'SilentlyContinue'

Write-Output '=== 1. remove useless policy keys (created earlier) ==='
Remove-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender' -Name DisableAntiSpyware -ErrorAction SilentlyContinue
Remove-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender' -Name DisableAntiVirus -ErrorAction SilentlyContinue
$pol = Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender' -ErrorAction SilentlyContinue
Write-Output ('policy DisableAntiSpyware now = ' + $pol.DisableAntiSpyware)

Write-Output ''
Write-Output '=== 2. tamper protection off attempt (registry) ==='
Set-ItemProperty -Path 'HKLM:\SOFTWARE\Microsoft\Windows Defender\Features' -Name TamperProtection -Value 4 -Type DWord -ErrorAction SilentlyContinue
Start-Sleep -Seconds 2
$f = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows Defender\Features' -ErrorAction SilentlyContinue
Write-Output ('Features\TamperProtection = ' + $f.TamperProtection)

Write-Output ''
Write-Output '=== 3. retry Set-MpPreference ==='
Set-MpPreference -DisableRealtimeMonitoring $true
Start-Sleep -Seconds 3
$p = Get-MpPreference
Write-Output ('pref DisableRealtimeMonitoring = ' + $p.DisableRealtimeMonitoring)
$s = Get-MpComputerStatus
Write-Output ('status RealTimeProtection      = ' + $s.RealTimeProtectionEnabled)
Write-Output ('status AMRunningMode           = ' + $s.AMRunningMode)
