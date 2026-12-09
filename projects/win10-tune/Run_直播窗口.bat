@echo off
chcp 936 >nul
title WorkBuddy 远程操作 · 实时直播台
color 0A
cd /d "%~dp0"
echo.
echo   ============================================================
echo     WorkBuddy 远程操作 · 实时直播台
echo   ============================================================
echo.
set "PSEXE=%SystemRoot%\System32\Windowspowershell\v1.0\powershell.exe"
"%PSEXE%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0Live_Mirror.ps1"
echo.
echo   直播台已退出。
pause
