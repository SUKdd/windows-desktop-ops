@echo off
setlocal
title Win10 老机器 体检 / 优化
set "LOGDIR=%~dp0_logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>&1
set "BATLOG=%LOGDIR%\bat_win10_tune.log"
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
echo    Win10 老机器 体检 / 优化
echo ============================================================
echo.
echo   [1] 只体检（推荐先做，不改任何设置）
echo   [2] 体检 + 执行优化
echo   [3] 体检 + 执行优化 + 深度清理
echo   [0] 退出
echo.
set /p choice=请输入编号并回车: 
echo [%date% %time%] 选择 = %choice% >>"%BATLOG%"

set "ARGS=-Report"
if "%choice%"=="2" set "ARGS=-Optimize"
if "%choice%"=="3" set "ARGS=-Optimize -Aggressive"
if "%choice%"=="0" exit /b

%PSEXE% -NoProfile -ExecutionPolicy Bypass -Command "& '%~dp0Win10_Tune.ps1' %ARGS% *>&1 | Tee-Object -FilePath '%~dp0_logs\win10_tune_latest.log'"

echo [%date% %time%] 退出码 = %errorlevel% >>"%BATLOG%"
echo.
echo 日志目录: %LOGDIR%
echo.
pause
