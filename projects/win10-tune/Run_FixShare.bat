@echo off
setlocal
title 局域网共享一键修复
set "LOGDIR=%~dp0_logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>&1
set "BATLOG=%LOGDIR%\bat_fixshare.log"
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
echo    局域网共享一键修复  (Win10 / Win11 通用)
echo ============================================================
echo.
echo   [1] 推荐 - 建专用账户 CMCC，开放全部共享（可读写）
echo   [2] 建专用账户，但共享权限只给「读取」
echo   [3] 省事 - 用 Guest 来宾（无密码，安全性低，24H2 上可能仍失败）
echo   [0] 退出
echo.
set /p choice=请输入编号并回车: 
echo [%date% %time%] 选择 = %choice% >>"%BATLOG%"

if "%choice%"=="1" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_share.ps1"
if "%choice%"=="2" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_share.ps1" -ReadOnly
if "%choice%"=="3" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_share.ps1" -Mode Guest
if "%choice%"=="0" exit /b

echo [%date% %time%] 退出码 = %errorlevel% >>"%BATLOG%"
echo.
echo 日志目录: %LOGDIR%
echo.
pause
