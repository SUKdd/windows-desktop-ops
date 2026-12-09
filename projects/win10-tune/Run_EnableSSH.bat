@echo off
setlocal
title 开启 OpenSSH 服务端（一次性）
set "LOGDIR=%~dp0_logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>&1
set "BATLOG=%LOGDIR%\bat_enable_ssh.log"
set "PSEXE=powershell.exe"
echo. >>"%BATLOG%"
echo ================ %date% %time% 启动 ================ >>"%BATLOG%"

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在申请管理员权限，请在弹出的窗口里点【是】...
    echo [%date% %time%] 非管理员，自提权 >>"%BATLOG%"
    %PSEXE% -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo ============================================================
echo    开启 OpenSSH 服务端（一次性设置）
echo ============================================================
echo.
echo   [1] 一键开启 SSH（推荐）
echo   [2] 开启 SSH + 顺便开启远程桌面（3389）
echo   [3] 强制离线（不联网，只用同目录的本地包）
echo   [4] 只做体检，不改系统（只生成日志）
echo   [0] 退出
echo.
set /p choice=请输入编号并回车: 
echo [%date% %time%] 选择 = %choice% >>"%BATLOG%"

set "ARGS="
set "OK=0"
if "%choice%"=="1" set "OK=1"
if "%choice%"=="2" set "OK=1"
if "%choice%"=="2" set "ARGS=-EnableRDP"
if "%choice%"=="3" set "OK=1"
if "%choice%"=="3" set "ARGS=-Offline"
if "%choice%"=="4" set "OK=1"
if "%choice%"=="4" set "ARGS=-Check"
if "%choice%"=="0" exit /b
if "%OK%"=="0" (
    echo 无效输入，已退出。
    pause
    exit /b
)

%PSEXE% -NoProfile -ExecutionPolicy Bypass -File "%~dp0enable_ssh.ps1" %ARGS% -NoPause 2>>"%LOGDIR%\bat_enable_ssh_stderr.log"

echo [%date% %time%] 退出码 = %errorlevel% >>"%BATLOG%"
echo.
echo 日志目录: %LOGDIR%
echo.
pause
