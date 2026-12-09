@echo off
chcp 936 >nul
title 连接笔记本
setlocal
echo.
echo   正在查找笔记本...
echo.
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "%~dp0连接笔记本.ps1"
if errorlevel 1 (
    echo.
    echo   没有找到笔记本。请确认笔记本已开机、已登录，且和本机连同一个路由器。
    echo.
    pause
    exit /b 1
)
echo.
echo   ------------------------------------------------------------
echo   已连上笔记本。下面就是笔记本的命令行，输入 exit 回车即可退出。
echo   ------------------------------------------------------------
echo.
"%SystemRoot%\System32\OpenSSH\ssh.exe" laptop
echo.
echo   已断开。
pause
