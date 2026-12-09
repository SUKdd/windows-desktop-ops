@echo off
chcp 65001 >nul 2>&1
title DESKMON // 台式机传感器终端
color 0A
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set PY="C:\Program Files\Python312\python.exe"

echo.
echo   [*] DESKMON - 正在连接台式机 ...
curl -sf -m 6 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 goto NOLINK

echo   [*] 链路正常，进入监控界面（按 Ctrl+C 退出）
timeout /t 1 >nul
rem 控制台尺寸由 deskmon_tui.py 自己按屏幕算，这里不用 mode con
%PY% "C:\Users\SKDD\DeskMon\deskmon_tui.py"
echo.
echo   [*] DeskMon 已退出。
pause
exit /b 0

:NOLINK
echo.
echo   [x] 连不上台式机的看板服务。
echo.
echo       排查顺序：
echo         1. 台式机是否开着机
echo         2. 台式机上 DeskMon 服务是否在跑
echo         3. 两台机器是否在同一网络
echo.
echo       也可以先双击桌面的「查看台式机传感器.bat」用浏览器看。
echo.
pause
exit /b 1
