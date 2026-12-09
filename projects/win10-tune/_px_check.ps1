$ErrorActionPreference = 'SilentlyContinue'
Write-Output ('CCC2  = ' + (Test-Path 'C:\Program Files\AMD\CCC2'))
Write-Output ('LocalAMD = ' + (Test-Path 'C:\Users\SKDD\AppData\Local\AMD'))

Write-Output ''
Write-Output '=== PowerXpress registry keys ==='
$keys = Get-ChildItem 'HKCU:\Software\ATI' -Recurse -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match 'ProfiledAppList|ProfilelessAppList|PowerXpress|Px4' }
foreach ($k in $keys) {
    Write-Output ('KEY: ' + $k.Name)
    foreach ($p in $k.Property) {
        $v = (Get-ItemProperty -LiteralPath $k.PSPath -Name $p).$p
        Write-Output ('   ' + $p + ' = ' + $v)
    }
}

Write-Output ''
Write-Output '=== Windows GPU prefs (UserGpuPreferences) ==='
$gp = Get-ItemProperty 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences' -ErrorAction SilentlyContinue
if ($gp) { $gp.Property | ForEach-Object { Write-Output ('   ' + $_ + ' = ' + $gp.$_) } }
else { Write-Output '   (key not found - never saved any preference in Windows Graphics Settings)' }

Write-Output ''
Write-Output '=== AMD executables ==='
Get-ChildItem 'C:\Program Files\AMD' -Recurse -Filter '*.exe' -Depth 3 -ErrorAction SilentlyContinue |
    Select-Object -First 8 | ForEach-Object { Write-Output ('   ' + $_.FullName) }
