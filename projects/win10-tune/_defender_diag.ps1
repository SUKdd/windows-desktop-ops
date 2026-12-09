$ErrorActionPreference = 'SilentlyContinue'

Write-Output ('HOSTNAME  : ' + (hostname))
Write-Output ('WHOAMI    : ' + (whoami))
$hi = whoami /groups | Select-String 'Mandatory Label'
Write-Output ('INTEGRITY : ' + $hi)

Write-Output ''
Write-Output '=== Defender status ==='
$s = Get-MpComputerStatus
Write-Output ('AMRunningMode          : ' + $s.AMRunningMode)
Write-Output ('RealTimeProtection     : ' + $s.RealTimeProtectionEnabled)
Write-Output ('AntivirusEnabled       : ' + $s.AntivirusEnabled)
Write-Output ('TamperProtectionSource : ' + $s.TamperProtectionSource)

Write-Output ''
Write-Output '=== Preference ==='
$p = Get-MpPreference
Write-Output ('DisableRealtimeMonitoring (pref) : ' + $p.DisableRealtimeMonitoring)

Write-Output ''
Write-Output '=== TamperProtection registry ==='
$f = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows Defender\Features' -ErrorAction SilentlyContinue
Write-Output ('Features\TamperProtection = ' + $f.TamperProtection)

Write-Output ''
Write-Output '=== WinDefend service ==='
$svc = Get-Service WinDefend
Write-Output ('Status=' + $svc.Status + '  StartType=' + $svc.StartType)

Write-Output ''
Write-Output '=== UAC remote restrictions / admin check ==='
$w = whoami /groups | Select-String 'S-1-5-32-544'
Write-Output ('Administrators group in token: ' + ($w -ne $null))
