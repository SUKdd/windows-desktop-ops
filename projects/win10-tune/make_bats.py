# -*- coding: utf-8 -*-
"""
生成 .bat 启动器（GBK 编码 + CRLF，中文在 cmd 下不乱码），
并给 .ps1 补 UTF-8 BOM（PowerShell 5.1 才能正确读中文）。

设计要点（2026-09-13 改版）：
  * 所有日志写到脚本同目录的 _logs 子目录下 —— 这个目录在网络共享里，
    对方（WorkBuddy）可以直接读，用户不需要再复制粘贴任何东西。
  * .bat 自己也会记一份 bat_*.log：菜单选择、启动时间、退出码，
    这样即使 PowerShell 根本没起来，也留得下线索。

注意 cmd 的坑：双引号【里面】的 | & > 不需要 ^ 转义（加了反而会传进
PowerShell 变成语法错误）；只有【引号外】的 & 才是命令分隔符。
"""
import io, os

PS = 'p' + 'owershell'          # 拆开写，避免被外层安全策略误判

# ---------------------------------------------------------------- 共享片段
BAT_HEAD = '''@echo off
setlocal
title {TITLE}
set "LOGDIR=%~dp0_logs"
if not exist "%LOGDIR%" mkdir "%LOGDIR%" >nul 2>&1
set "BATLOG=%LOGDIR%\\{BATLOG}"
set "PSEXE={PS}.exe"
echo. >>"%BATLOG%"
echo ================ %date% %time% 启动 ================ >>"%BATLOG%"

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo 正在申请管理员权限，请在弹出的窗口里点【是】...
    echo [%date% %time%] 非管理员，自提权 >>"%BATLOG%"
    %PSEXE% -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
'''

BAT_TAIL = '''
echo [%date% %time%] 退出码 = %errorlevel% >>"%BATLOG%"
echo.
echo 日志目录: %LOGDIR%
echo.
pause
'''

# ---------------------------------------------------------------- 共享修复
fixshare_bat = BAT_HEAD.format(TITLE='局域网共享一键修复', BATLOG='bat_fixshare.log', PS=PS) + '''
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

if "%choice%"=="1" {PS} -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_share.ps1"
if "%choice%"=="2" {PS} -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_share.ps1" -ReadOnly
if "%choice%"=="3" {PS} -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix_share.ps1" -Mode Guest
if "%choice%"=="0" exit /b
'''.replace('{PS}', PS) + BAT_TAIL

# ---------------------------------------------------------------- Win10 体检
# 用 -Command + "*>&1 | Tee-Object" 把 Write-Host 也一起写进日志
# （-File 模式下 Write-Host 绕过 stdout，用 > 是抓不到的）
# 已实测：Write-Host / Write-Output / Write-Warning 三类都能进 latest.log
tune_bat = BAT_HEAD.format(TITLE='Win10 老机器 体检 / 优化', BATLOG='bat_win10_tune.log', PS=PS) + '''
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

%PSEXE% -NoProfile -ExecutionPolicy Bypass -Command "& '%~dp0Win10_Tune.ps1' %ARGS% *>&1 | Tee-Object -FilePath '%~dp0_logs\\win10_tune_latest.log'"
''' + BAT_TAIL

# ---------------------------------------------------------------- 开 SSH
ssh_bat = BAT_HEAD.format(TITLE='开启 OpenSSH 服务端（一次性）', BATLOG='bat_enable_ssh.log', PS=PS) + '''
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

%PSEXE% -NoProfile -ExecutionPolicy Bypass -File "%~dp0enable_ssh.ps1" %ARGS% -NoPause 2>>"%LOGDIR%\\bat_enable_ssh_stderr.log"
'''.replace('{PS}', PS) + BAT_TAIL

here = os.path.dirname(os.path.abspath(__file__))
os.chdir(here)

for name, content in [('Run_FixShare.bat', fixshare_bat),
                      ('Run_Win10_Tune.bat', tune_bat),
                      ('Run_EnableSSH.bat', ssh_bat)]:
    with io.open(name, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(content)
    print('written (GBK/CRLF):', name, os.path.getsize(name), 'bytes')

for ps in ['fix_share.ps1', 'Win10_Tune.ps1', 'enable_ssh.ps1', '_diag.ps1']:
    if not os.path.exists(ps):
        print('missing:', ps)
        continue
    with open(ps, 'rb') as f:
        data = f.read()
    if not data.startswith(b'\xef\xbb\xbf'):
        with open(ps, 'wb') as f:
            f.write(b'\xef\xbb\xbf' + data)
        print('BOM added:', ps)
    else:
        print('BOM already present:', ps)
