$ErrorActionPreference = 'Stop'
$url = 'https://registry.npmmirror.com/-/binary/git-for-windows/v2.47.1.windows.1/Git-2.47.1-64-bit.exe'
$out = 'C:\Users\SKDD\git_setup.exe'
Write-Output ('DOWNLOAD_START ' + (Get-Date -Format 'HH:mm:ss'))
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing
$len = (Get-Item $out).Length
Write-Output ('DOWNLOAD_OK size=' + $len)
Write-Output ('INSTALL_START ' + (Get-Date -Format 'HH:mm:ss'))
$proc = Start-Process -FilePath $out -ArgumentList '/VERYSILENT','/NORESTART' -PassThru -Wait
Write-Output ('INSTALL_EXIT=' + $proc.ExitCode)
Write-Output ('BASH_NOW=' + (Test-Path 'C:\Program Files\Git\bin\bash.exe'))
