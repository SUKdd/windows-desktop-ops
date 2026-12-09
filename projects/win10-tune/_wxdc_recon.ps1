<#
  网心云电脑宝 / OneThingPcLite —— 卸载前侦察（只读）
  目标：把"要删什么"全部列清楚，再决定怎么删最干净
#>
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}
function Sec { param([string]$t) Write-Output ''; Write-Output ('=' * 70); Write-Output "  $t"; Write-Output ('=' * 70) }

Sec '1. 安装目录与体积'
foreach ($d in @('C:\Program Files\OneThingPcLite', 'C:\Program Files (x86)\OneThingPcLite',
                 "$env:ProgramData\OneThingPcLite", "$env:LOCALAPPDATA\OneThingPcLite")) {
    if (Test-Path $d) {
        $f = @(Get-ChildItem $d -Recurse -Force -File -ErrorAction SilentlyContinue)
        $sz = ($f | Measure-Object -Property Length -Sum).Sum
        Write-Output ("  [{0}]" -f $d)
        Write-Output ("     文件 {0} 个，共 {1:N1} MB" -f $f.Count, ($sz / 1MB))
    }
}

Sec '2. 根目录下的文件（含隐藏）'
try {
    Get-ChildItem 'C:\Program Files\OneThingPcLite' -Force -ErrorAction SilentlyContinue |
        Sort-Object Name | ForEach-Object {
            $t = '<DIR>'
            if (-not $_.PSIsContainer) { $t = "{0,10} B" -f $_.Length }
            Write-Output ("  {0}  {1}  {2}" -f $_.LastWriteTime.ToString('MM-dd HH:mm'), $t, $_.Name)
        }
} catch { Write-Output ("  出错: {0}" -f $_.Exception.Message) }

Sec '3. 卸载注册表项（找官方卸载程序）'
$found = $false
foreach ($root in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
                    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
                    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*')) {
    Get-ItemProperty $root -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -match '网心|电脑宝|OneThing|wangxin|gulu|星云' -or $_.InstallLocation -match 'OneThing' } |
        ForEach-Object {
            $found = $true
            Write-Output ("  键名        : {0}" -f $_.PSChildName)
            Write-Output ("  DisplayName : {0}" -f $_.DisplayName)
            Write-Output ("  Publisher   : {0}" -f $_.Publisher)
            Write-Output ("  Version     : {0}" -f $_.DisplayVersion)
            Write-Output ("  InstallLoc  : {0}" -f $_.InstallLocation)
            Write-Output ("  Uninstall   : {0}" -f $_.UninstallString)
            Write-Output ("  QuietUninst : {0}" -f $_.QuietUninstallString)
            Write-Output ''
        }
}
if (-not $found) { Write-Output '  没有找到卸载注册表项（可能是绿色安装/服务形式）' }

Sec '4. 相关服务'
Get-CimInstance Win32_Service -ErrorAction SilentlyContinue |
    Where-Object { $_.PathName -match 'OneThing|wangxin|gulu|oc-|supervisor' -or $_.Name -match 'oc-|OneThing|wangxin|gulu' } |
    ForEach-Object {
        Write-Output ("  {0}" -f $_.Name)
        Write-Output ("     显示名  : {0}" -f $_.DisplayName)
        Write-Output ("     路径    : {0}" -f $_.PathName)
        Write-Output ("     启动    : {0}   状态: {1}   退出码: {2}" -f $_.StartMode, $_.State, $_.ExitCode)
        Write-Output ''
    }

Sec '5. 相关计划任务'
Get-ScheduledTask -ErrorAction SilentlyContinue |
    Where-Object { $_.TaskName -match 'OneThing|网心|电脑宝|wangxin|gulu|oc-|supervisor' -or $_.Actions.Execute -match 'OneThing|gulu' } |
    ForEach-Object {
        Write-Output ("  {0}  [{1}]" -f $_.TaskName, $_.TaskPath)
        foreach ($a in $_.Actions) { Write-Output ("      执行: {0} {1}" -f $a.Execute, $a.Arguments) }
    }

Sec '6. 相关进程（含完整命令行）'
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.ExecutablePath -match 'OneThing' -or $_.CommandLine -match 'OneThing|gulu|oc-' } |
    ForEach-Object {
        Write-Output ("  {0}  PID={1}  内存={2:N0} MB" -f $_.Name, $_.ProcessId, ($_.WorkingSetSize/1MB))
        Write-Output ("      路径: {0}" -f $_.ExecutablePath)
        Write-Output ("      命令: {0}" -f $_.CommandLine)
    }

Sec '7. 它装了驱动吗（P2P 类软件常装网络过滤驱动）'
Get-CimInstance Win32_SystemDriver -ErrorAction SilentlyContinue |
    Where-Object { $_.PathName -match 'OneThing|gulu|wangxin' -or $_.Name -match 'gulu|wangxin|onehing' } |
    ForEach-Object { Write-Output ("  {0}  启动={1}  状态={2}  路径={3}" -f $_.Name, $_.StartMode, $_.State, $_.PathName) }
Write-Output '  （以上为空则表示没装内核驱动）'

Sec '8. 它加过的防火墙规则'
try {
    Get-NetFirewallRule -ErrorAction SilentlyContinue |
        Where-Object { $_.DisplayName -match 'OneThing|网心|gulu|电脑宝|supervisor' } |
        ForEach-Object { Write-Output ("  {0}  启用={1}  方向={2}" -f $_.DisplayName, $_.Enabled, $_.Direction) }
} catch {}

Sec '9. 开机自启 / 其它残留'
foreach ($p in @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run',
                 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run',
                 'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run')) {
    $k = Get-ItemProperty $p -ErrorAction SilentlyContinue
    if ($k) {
        $k.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' -and "$($_.Value)" -match 'OneThing|gulu|oc-' } |
            ForEach-Object { Write-Output ("  [{0}] {1} = {2}" -f $p, $_.Name, $_.Value) }
    }
}
Write-Output ''
Write-Output '  它的配置/日志目录:'
foreach ($d in @("$env:ProgramData\OneThingPcLite", "$env:LOCALAPPDATA\OneThingPcLite",
                 "$env:APPDATA\OneThingPcLite", 'C:\Program Files\OneThingPcLite\Bin\plugin')) {
    if (Test-Path $d) { Write-Output ("    {0}" -f $d) }
}

Sec '10. 系统还原是否可用（卸载前的保险）'
try {
    $sr = Get-ComputerRestorePoint -ErrorAction SilentlyContinue
    $prot = (Get-CimInstance -Namespace root\default -ClassName SystemRestoreConfig -ErrorAction SilentlyContinue)
    $rp = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore' -ErrorAction SilentlyContinue
    Write-Output ("  SystemRestore 已启用: {0}" -f $rp.RPSessionInterval)
    $vss = & vssadmin list shadowstorage 2>&1 | Select-String 'C:'
    Write-Output ("  卷影副本: {0}" -f ($vss -join ' '))
    if ($sr) { Write-Output ("  已有还原点 {0} 个" -f @($sr).Count) } else { Write-Output '  没有还原点' }
} catch { Write-Output ("  查询失败: {0}" -f $_.Exception.Message) }

Write-Output ''
Write-Output '===== 侦察结束 ====='
