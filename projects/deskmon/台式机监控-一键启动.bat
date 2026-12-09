@echo off
chcp 936 >nul
title 台式机监控 - 一键启动
color 0A
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo.
echo   ============================================
echo     台式机监控 · 一键启动
echo   ============================================
echo.
echo   [1/3] 检查到台式机的数据链路...
curl -sf -m 5 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 goto NOLINK
echo         链路正常
echo.
echo   [2/3] 启动终端实时看板（推荐，全屏绿字）
echo         （若本机没有 Python，会自动改开网页版）
echo.
timeout /t 1 >nul
if exist "C:\Users\SKDD\DeskMon\deskmon_tui.py" (
  "%PY%" "C:\Users\SKDD\DeskMon\deskmon_tui.py"
  if errorlevel 9009 goto WEB
  echo.
  echo   [*] 终端看板已退出。
  pause
  exit /b 0
)

:WEB
echo   [3/3] 打开网页版看板...
start "" http://127.0.0.1:8777/
echo.
echo   已用浏览器打开。若页面空白，请等 2 秒刷新。
pause
exit /b 0

:NOLINK
echo         [x] 连不上台式机看板服务（本机 127.0.0.1:8777）
echo.
echo   排查顺序：
echo     1. 台式机是否开机
echo     2. 台式机 DeskMon 服务 / SSH 隧道是否在跑
echo     3. 两台机器是否在同一局域网
echo.
echo   也可以再点一次桌面的「查看台式机传感器.bat」试试网页版。
echo.
pause
exit /b 1
