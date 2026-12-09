$ErrorActionPreference = 'Stop'
New-Item -Path 'HKLM:\SOFTWARE\OpenSSH' -Force | Out-Null
Set-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell -Value 'C:\Program Files\Git\bin\bash.exe' -Type String
$v = (Get-ItemProperty 'HKLM:\SOFTWARE\OpenSSH').DefaultShell
Write-Output ('DEFAULT_SHELL=' + $v)
