<#
  核对：Get-Service 的 StartType 和注册表里的 Start 值到底哪个对
  注册表 HKLM\SYSTEM\CurrentControlSet\Services\<名>\Start :
     0=Boot 1=System 2=Automatic 3=Manual 4=Disabled
  这是权威值。
#>
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

$map = @{0='Boot';1='System';2='Automatic';3='Manual';4='Disabled'}

$names = @('ShareMouse Service','SysMain','WSearch','DiagTrack','MapsBroker','edgeupdate','UsoSvc','DoSvc','dam','Spooler','wuauserv','oc-supervisord')

Write-Output ("{0,-24} {1,-9} {2,-9} {3,-14} {4,-10}" -f '服务名','注册表','延迟启动','Get-Service','运行状态')
Write-Output ('-' * 78)

foreach ($n in $names) {
    $reg = "HKLM:\SYSTEM\CurrentControlSet\Services\$n"
    $sv = (Get-ItemProperty -Path $reg -Name 'Start' -ErrorAction SilentlyContinue).Start
    $ds = (Get-ItemProperty -Path $reg -Name 'DelayedAutoStart' -ErrorAction SilentlyContinue).DelayedAutoStart
    $txt = '?'
    if ($null -ne $sv -and $map.ContainsKey([int]$sv)) { $txt = $map[[int]$sv] }
    if ($null -eq $sv) { $txt = '(键不存在)' }

    $s = Get-Service -Name $n -ErrorAction SilentlyContinue
    $st = '(无此服务)'
    $stat = ''
    if ($s) {
        $st = [string]$s.StartType
        $stat = [string]$s.Status
    }

    Write-Output ("{0,-24} {1,-9} {2,-9} {3,-14} {4,-10}" -f $n, $txt, $ds, $st, $stat)
}

Write-Output ''
Write-Output '--- 当前 PowerShell 版本 ---'
Write-Output $PSVersionTable.PSVersion.ToString()
Write-Output ''
Write-Output '--- Get-Service 对象上到底有没有 StartType 这个属性 ---'
$o = Get-Service -Name 'SysMain' -ErrorAction SilentlyContinue
if ($o) {
    Write-Output ("类型: {0}" -f $o.GetType().FullName)
    $has = $o.PSObject.Properties.Name -contains 'StartType'
    Write-Output ("有 StartType 属性: {0}" -f $has)
    if ($has) { Write-Output ("StartType 值 = '{0}'" -f $o.StartType) }
    Write-Output ("所有属性: {0}" -f (($o.PSObject.Properties.Name) -join ', '))
}
