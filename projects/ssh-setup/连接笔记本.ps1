# -*- coding: utf-8 -*-
# 连接笔记本.ps1
# 作用：自动找到笔记本的当前 IP -> 更新 ~/.ssh/config 里的 laptop 别名 -> 返回退出码给 bat
#
# 背景：笔记本走 DHCP，IP 会变
#   2026-09-25  192.168.5.184   (用户 SKDD,      主机 DESKTOP-HRJVEKE)
#   2026-10-18  10.50.67.252    (用户 Administrator)
#   2026-10-19  192.168.31.195  (用户 Administrator, 主机 PC-20260707ZDMG)
# 所以不要把 IP 写死，每次连接前先扫一遍本机所在的网段。

$Key    = 'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\win10-tune\_keys\id_wb'
$User   = 'Administrator'
$Alias  = 'laptop'
$Ssh    = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe'
$CfgDir = Join-Path $env:USERPROFILE '.ssh'
$Cfg    = Join-Path $CfgDir 'config'

function Say($m) { Write-Host $m }

function Test-Login([string]$ip) {
    $so = [System.IO.Path]::GetTempFileName()
    $se = [System.IO.Path]::GetTempFileName()
    try {
        $argstr = '-i "' + $Key + '" -o BatchMode=yes -o StrictHostKeyChecking=accept-new ' +
                  '-o ConnectTimeout=6 -o PreferredAuthentications=publickey "' +
                  $User + '@' + $ip + '" "hostname"'
        $p = Start-Process -FilePath $Ssh -ArgumentList $argstr -NoNewWindow -Wait -PassThru `
                           -RedirectStandardOutput $so -RedirectStandardError $se
        $out = ''
        if (Test-Path $so) { $out = [System.IO.File]::ReadAllText($so).Trim() }
        return [pscustomobject]@{ Ok = ($p.ExitCode -eq 0); Host = $out }
    } catch {
        return [pscustomobject]@{ Ok = $false; Host = '' }
    } finally {
        Remove-Item $so, $se -ErrorAction SilentlyContinue
    }
}

function Get-ConfiguredIP {
    if (-not (Test-Path $Cfg)) { return $null }
    $inBlock = $false
    foreach ($l in (Get-Content $Cfg)) {
        if ($l -match '^\s*Host\s+(.+)$') {
            $inBlock = (($Matches[1] -split '\s+') -contains $Alias)
            continue
        }
        if ($inBlock -and $l -match '^\s*HostName\s+(\S+)\s*$') { return $Matches[1] }
    }
    return $null
}

function Get-LocalPrefixes {
    $skip = 'VMware|vEthernet|Loopback|蓝牙|本地连接|Bluetooth'
    $found = @()
    try {
        Get-NetIPAddress -AddressFamily IPv4 | Where-Object {
            $_.IPAddress -notlike '127.*' -and
            $_.IPAddress -notlike '169.254.*' -and
            $_.PrefixLength -le 24 -and
            $_.InterfaceAlias -notmatch $skip
        } | ForEach-Object {
            $o = $_.IPAddress.Split('.')
            $found += ('{0}.{1}.{2}.' -f $o[0], $o[1], $o[2])
        }
    } catch { }
    return ($found | Select-Object -Unique)
}

function Find-Hosts([string[]]$prefixes) {
    $tasks = @()
    foreach ($p in $prefixes) {
        foreach ($i in 1..254) {
            $ip = "$p$i"
            try {
                $c = New-Object System.Net.Sockets.TcpClient
                [void]$c.BeginConnect($ip, 22, $null, $null)
                $tasks += [pscustomobject]@{ IP = $ip; C = $c }
            } catch { }
        }
    }
    Start-Sleep -Milliseconds 2500
    $open = @()
    foreach ($t in $tasks) {
        try { if ($t.C.Connected) { $open += $t.IP } } catch { }
        try { $t.C.Close() } catch { }
    }
    return $open
}

function Set-LaptopConfig([string]$ip) {
    if (-not (Test-Path $CfgDir)) { New-Item -ItemType Directory -Path $CfgDir -Force | Out-Null }
    $block = @(
        "Host $Alias",
        "  HostName $ip",
        "  User $User",
        "  IdentityFile `"$Key`"",
        "  IdentitiesOnly yes",
        "  StrictHostKeyChecking accept-new",
        "  ServerAliveInterval 30",
        "  ServerAliveCountMax 3"
    )
    $old = @()
    if (Test-Path $Cfg) { $old = @(Get-Content $Cfg) }
    $new = New-Object 'System.Collections.Generic.List[string]'
    $i = 0
    $replaced = $false
    while ($i -lt $old.Count) {
        $l = $old[$i]
        if (-not $replaced -and $l -match '^\s*Host\s+(.+)$' -and (($Matches[1] -split '\s+') -contains $Alias)) {
            $replaced = $true
            foreach ($b in $block) { $new.Add($b) }
            $i++
            while ($i -lt $old.Count -and $old[$i] -notmatch '^\s*Host\s+') { $i++ }
            continue
        }
        $new.Add($l)
        $i++
    }
    if (-not $replaced) {
        if ($new.Count -gt 0) { $new.Add('') }
        foreach ($b in $block) { $new.Add($b) }
    }
    [System.IO.File]::WriteAllLines($Cfg, $new.ToArray(), (New-Object System.Text.UTF8Encoding($false)))
}

# ---------- 主流程 ----------
Say ''
Say '=== 连接笔记本 ==='

if (-not (Test-Path $Ssh)) {
    Say '找不到 ssh.exe，无法连接。'
    exit 1
}
if (-not (Test-Path $Key)) {
    Say "找不到密钥：$Key"
    exit 1
}

$ip = $null

# 1) 先试配置文件里已有的地址（最快）
$cur = Get-ConfiguredIP
if ($cur) {
    Say "尝试上次的地址 $cur ..."
    $r = Test-Login $cur
    if ($r.Ok) { $ip = $cur }
}

# 2) 不行就扫本机所在网段
if (-not $ip) {
    $prefixes = Get-LocalPrefixes
    if ($prefixes.Count -eq 0) {
        Say '本机没有可用的局域网地址（没连上 Wi-Fi/网线？）。'
        exit 1
    }
    Say ("扫描网段: " + ($prefixes -join ' '))
    $hosts = Find-Hosts $prefixes
    Say ("发现开了 22 端口的主机: " + (($hosts -join ' ') -replace '^$', '无'))
    foreach ($h in $hosts) {
        Say "  尝试 $h ..."
        $r = Test-Login $h
        if ($r.Ok -and $r.Host.Length -gt 0) {
            $ip = $h
            Say ("  ✓ 是笔记本：" + $r.Host)
            break
        }
    }
}

if (-not $ip) {
    Say ''
    Say '没有找到笔记本。'
    Say '请确认：笔记本已开机、已登录、和本机连的是同一个路由器/Wi-Fi。'
    exit 1
}

Set-LaptopConfig $ip
Say ''
Say "已写入 $Cfg"
Say "笔记本 = $User@$ip  （别名：ssh $Alias）"
exit 0
