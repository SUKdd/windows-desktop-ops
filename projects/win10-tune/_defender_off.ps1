$ErrorActionPreference = 'SilentlyContinue'

Write-Output '=== BEFORE ==='
$s = Get-MpComputerStatus
Write-Output ('AMServiceEnabled       : ' + $s.AMServiceEnabled)
Write-Output ('RealTimeProtection    : ' + $s.RealTimeProtectionEnabled)
Write-Output ('AntivirusEnabled      : ' + $s.AntivirusEnabled)
Write-Output ('TamperProtectionSrc   : ' + $s.TamperProtectionSource)
Write-Output ('QuickScanEndTime      : ' + $s.QuickScanEndTime)

Write-Output ''
Write-Output '=== TRY: DisableRealtimeMonitoring ==='
Set-MpPreference -DisableRealtimeMonitoring $true
Start-Sleep -Seconds 2
$s2 = Get-MpComputerStatus
Write-Output ('RealTimeProtection    : ' + $s2.RealTimeProtectionEnabled)

if ($s2.RealTimeProtectionEnabled) {
    Write-Output ''
    Write-Output '=== TRY: policy DisableAntiSpyware (older builds honor this) ==='
    New-Item -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender' -Force | Out-Null
    Set-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender' -Name DisableAntiSpyware -Value 1 -Type DWord
    Set-ItemProperty -Path 'HKLM:\SOFTWARE\Policies\Microsoft\Windows Defender' -Name DisableAntiVirus -Value 1 -Type DWord
    Start-Sleep -Seconds 2
    $s3 = Get-MpComputerStatus
    Write-Output ('RealTimeProtection    : ' + $s3.RealTimeProtectionEnabled)
    Write-Output ('AMServiceEnabled      : ' + $s3.AMServiceEnabled)
}

Write-Output ''
Write-Output '=== FINAL ==='
$f = Get-MpComputerStatus
Write-Output ('RealTimeProtection    : ' + $f.RealTimeProtectionEnabled)
Write-Output ('AntivirusEnabled      : ' + $f.AntivirusEnabled)
Write-Output ('AMServiceEnabled      : ' + $f.AMServiceEnabled)
