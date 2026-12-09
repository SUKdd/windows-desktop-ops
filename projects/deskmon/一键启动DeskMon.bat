@echo off
chcp 936 >nul
title DeskMon 一键启动
setlocal

set "PYW=C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\pythonw.exe"
set "PYC=C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\python.exe"
set "GUI=C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon\deskmon_gui.py"
set "START_VBS=C:\Users\SKDD.I5-14600KF-SKDD\AppData\Local\DeskMon\start_deskmon.vbs"
set "URL=http://127.0.0.1:8777/"

echo ============================================
echo   DeskMon 一键启动
echo ============================================
echo.

rem ---- 1. 若看板服务没在跑，先拉起服务 + 隧道 ----
curl -sf -m 2 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 (
  echo   [1/3] 看板服务未运行，正在启动...
  if exist "%START_VBS%" (
    wscript //B "%START_VBS%"
    timeout /t 3 /nobreak >nul
  ) else (
    echo   [!] 未找到已部署服务，尝试直接启动...
    start "" /B "%PYC%" "C:\Users\SKDD.I5-14600KF-SKDD\AppData\Local\DeskMon\deskmon_server.py"
    timeout /t 2 /nobreak >nul
  )
) else (
  echo   [1/3] 看板服务已在运行
)

rem ---- 2. 打开原生图形界面 ----
echo   [2/3] 打开 DeskMon 图形界面...
start "" "%PYW%" "%GUI%"

rem ---- 3. 顺带打开网页看板 ----
echo   [3/3] 打开网页看板...
start "" "%URL%"

echo.
echo   已完成。关闭图形界面窗口即可退出（服务会继续在后台跑）。
timeout /t 2 >nul
exit /b 0
