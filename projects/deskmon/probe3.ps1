$ErrorActionPreference = 'SilentlyContinue'
Write-Output '=== AIDA64 / HWiNFO 进程 ==='
Get-Process aida64,HWiNFO64 | ForEach-Object {
    Write-Output ("PID={0}  NAME={1}" -f $_.Id, $_.ProcessName)
    Write-Output ("  PATH={0}" -f $_.Path)
    Write-Output ("  TITLE={0}" -f $_.MainWindowTitle)
    Write-Output ("  CWD= {0}" -f (Get-CimInstance Win32_Process -Filter ("ProcessId=" + $_.Id)).CommandLine)
}

Write-Output ''
Write-Output '=== 监听端口 ==='
Get-NetTCPConnection -State Listen | ForEach-Object {
    $pn = (Get-Process -Id $_.OwningProcess).ProcessName
    Write-Output ("  {0}:{1}  pid={2} {3}" -f $_.LocalAddress, $_.LocalPort, $_.OwningProcess, $pn)
}

Write-Output ''
Write-Output '=== 找 aida64.ini（限定常见位置）==='
$roots = @(
    'C:\图吧工具箱',
    "$env:APPDATA",
    "$env:LOCALAPPDATA",
    'C:\ProgramData',
    'C:\Program Files',
    'C:\Program Files (x86)',
    "$env:USERPROFILE\Desktop",
    "$env:USERPROFILE\Documents"
)
foreach ($r in $roots) {
    Get-ChildItem -Path $r -Recurse -Filter 'aida64.ini' -ErrorAction SilentlyContinue -Force |
        ForEach-Object { Write-Output ("  HIT {0}" -f $_.FullName) }
}

Write-Output ''
Write-Output '=== AIDA64 目录里所有 ini/cfg ==='
Get-ChildItem -Path 'C:\图吧工具箱\图吧工具箱202507\tools\综合检测\AIDA64' -Force |
    Where-Object { $_.Extension -in '.ini','.cfg','.txt','.log' } |
    ForEach-Object { Write-Output ("  {0}  {1} bytes  {2}" -f $_.Name, $_.Length, $_.LastWriteTime) }

Write-Output ''
Write-Output '=== 本机 IP / 主机名 ==='
Write-Output ("HOST={0}" -f $env:COMPUTERNAME)
Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    ForEach-Object { Write-Output ("  {0}  {1}  {2}" -f $_.InterfaceAlias, $_.IPAddress, $_.PrefixLength) }
