# _live_restart.ps1 —— 直播台卡在 WMI 查询里了，重启一下窗口
$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::GetEncoding(936) } catch {}

Write-Output '--- 关闭卡住的直播台 ---'
& (Join-Path $PSScriptRoot '_live_open.ps1') -Close

Start-Sleep -Seconds 2

Write-Output ''
Write-Output '--- 重新打开 ---'
& (Join-Path $PSScriptRoot '_live_open.ps1')
