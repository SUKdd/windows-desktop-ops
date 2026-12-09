@echo off
chcp 65001 >nul
title DeskMon 天气测试（笔记本）
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set DESKMON_URL=http://127.0.0.1:8777/data
set "PY=C:\Program Files\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo.
echo   ============================================
echo     DeskMon 天气测试（笔记本）
echo   ============================================
echo.
echo   [1/2] 检查到台式机的天气数据链路...
curl -sf -m 5 -o NUL http://127.0.0.1:8777/weather
if errorlevel 1 goto NOLINK
echo         链路正常
echo.
echo   [2/2] 关闭旧界面并打开「今日穿搭」...
"%PY%" "C:\Users\SKDD\DeskMon\_laptop_start_outfit.py"
echo.
echo   [*] 若窗口没弹出，请看上面输出。
pause
exit /b 0

:NOLINK
echo         [x] 连不上台式机天气接口（本机 127.0.0.1:8777/weather）
echo.
echo   请确认台式机 DeskMon 服务与 SSH 隧道正常。
pause
exit /b 1
