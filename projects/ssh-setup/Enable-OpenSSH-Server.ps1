# Enable OpenSSH Server on Windows. Idempotent - safe to run repeatedly.
# Must be run as Administrator (elevated PowerShell).
# Works on both the desktop and the laptop.

$ErrorActionPreference = 'Continue'
$log = Join-Path $PSScriptRoot 'setup.log'

function Say($m) {
  $line = (Get-Date -Format 'HH:mm:ss') + '  ' + $m
  Write-Host $line
  try { Add-Content -Path $log -Value $line -Encoding UTF8 } catch {}
}

Say ('===== START ' + (Get-Date) + ' =====')
$me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
Say ('User: ' + $me)
$isAdmin = (New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
Say ('Elevated: ' + $isAdmin)
if (-not $isAdmin) { Say 'FAIL: Administrator rights required. Aborting.'; exit 1 }

# 1) Install the OpenSSH Server capability
try {
  $cap = Get-WindowsCapability -Online -Name 'OpenSSH.Server*' -ErrorAction Stop
  Say ('Capability (before): ' + $cap.State)
  if ($cap.State -ne 'Installed') {
    $res = Add-WindowsCapability -Online -Name $cap.Name
    Say ('Add-WindowsCapability -> RestartNeeded=' + $res.RestartNeeded)
  }
  Say ('Capability (after): ' + (Get-WindowsCapability -Online -Name 'OpenSSH.Server*').State)
} catch {
  Say ('ERROR capability: ' + $_.Exception.Message)
}

# 2) Start sshd and make it auto-start
try {
  Set-Service -Name sshd -StartupType Automatic -ErrorAction Stop
  Start-Service sshd -ErrorAction Stop
  $svc = Get-Service sshd
  Say ('sshd: Status=' + $svc.Status + ' StartType=' + $svc.StartType)
} catch {
  Say ('ERROR service: ' + $_.Exception.Message)
}

# 3) Default login shell = PowerShell (default is cmd.exe)
try {
  if (-not (Test-Path 'HKLM:\SOFTWARE\OpenSSH')) { New-Item -Path 'HKLM:\SOFTWARE\OpenSSH' -Force | Out-Null }
  New-ItemProperty -Path 'HKLM:\SOFTWARE\OpenSSH' -Name DefaultShell `
    -Value "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" `
    -PropertyType String -Force | Out-Null
  Say 'DefaultShell set to PowerShell'
} catch {
  Say ('ERROR default shell: ' + $_.Exception.Message)
}

# 4) Firewall - allow inbound TCP 22
try {
  $rule = Get-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -ErrorAction SilentlyContinue
  if (-not $rule) {
    New-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -DisplayName 'OpenSSH Server (sshd)' `
      -Enabled True -Direction Inbound -Protocol TCP -Action Allow -LocalPort 22 | Out-Null
    Say 'Firewall rule: created'
  } else {
    Set-NetFirewallRule -Name 'OpenSSH-Server-In-TCP' -Enabled True
    Say 'Firewall rule: already existed, enabled'
  }
} catch {
  Say ('ERROR firewall: ' + $_.Exception.Message)
}

# 5) Register this machine's public key so the other machine can log in without a password
$pubPath = Join-Path $env:USERPROFILE '.ssh\id_rsa.pub'
$pub = $null
if (Test-Path $pubPath) { $pub = (Get-Content $pubPath -Raw).Trim() }

$admKeys = 'C:\ProgramData\ssh\administrators_authorized_keys'
$userKeys = Join-Path $env:USERPROFILE '.ssh\authorized_keys'

if ($pub) {
  foreach ($target in @($userKeys, $admKeys)) {
    try {
      $dir = Split-Path $target -Parent
      if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
      if (-not (Test-Path $target)) { New-Item -ItemType File -Force -Path $target | Out-Null }
      $cur = Get-Content $target -Raw -ErrorAction SilentlyContinue
      if ($cur -notmatch [regex]::Escape($pub)) {
        Add-Content -Path $target -Value $pub -Encoding UTF8
        Say ('public key added to ' + $target)
      } else {
        Say ('public key already in ' + $target)
      }
    } catch {
      Say ('ERROR key ' + $target + ' : ' + $_.Exception.Message)
    }
  }
  # administrators_authorized_keys must not be writable by normal users
  try {
    & "$env:SystemRoot\System32\icacls.exe" $admKeys /inheritance:r /grant 'SYSTEM:F' /grant 'BUILTIN\Administrators:F' | Out-Null
    Say 'ACL fixed on administrators_authorized_keys'
  } catch {
    Say ('ERROR icacls: ' + $_.Exception.Message)
  }
} else {
  Say ('WARN: no public key found at ' + $pubPath)
}

# 6) Verify
try {
  $l = Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue |
       Where-Object { $_.LocalPort -eq 22 } | Select-Object -First 1
  if ($l) { Say ('LISTENING on ' + $l.LocalAddress + ':' + $l.LocalPort) }
  else    { Say 'NOT LISTENING on port 22' }
} catch {
  Say ('ERROR verify: ' + $_.Exception.Message)
}

Say 'DONE'
Say ('===== END ' + (Get-Date) + ' =====')
