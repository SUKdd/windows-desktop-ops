@echo off
chcp 936 >nul
title 天气与空气质量 - 测试
color 0B
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
set "PY=C:\Program Files\Python312\python.exe"
set "GUI=C:\Users\SKDD\DeskMon\deskmon_gui.py"

echo.
echo   ============================================
echo     天气与空气质量 · 测试入口
echo   ============================================
echo.
echo   [1/2] 检查台式机数据链路...
curl -sf -m 5 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 goto NOLINK
curl -sf -m 5 -o NUL http://127.0.0.1:8777/weather
if errorlevel 1 goto NOWEATHER
echo         链路与天气接口正常
echo.
echo   [2/2] 打开天气界面（固定在天气页，不自动翻页）...
echo         关闭窗口即可退出。
echo.
start "" "%PY%" "%GUI%" --tab weather --no-rotate
timeout /t 2 >nul
exit /b 0

:NOLINK
echo         [x] 连不上台式机看板服务（127.0.0.1:8777）
echo.
echo         请确认：台式机已开机，且 DeskMon 服务 / 隧道在跑。
pause
exit /b 1

:NOWEATHER
echo         [x] 看板服务在，但 /weather 暂时无数据
echo.
echo         可稍后重试，或先双击「台式机监控-一键启动.bat」看传感器。
pause
exit /b 1
