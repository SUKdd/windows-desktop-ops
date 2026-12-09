@echo off
cd /d "%~dp0"
rem 本地服务（localhost = 安全上下文，摄像头/麦克风可用）；端口 8124 避开僵尸占用
set "PYW=C:\Program Files\Python312\pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw"
netstat -ano | findstr /c::8124 >nul 2>&1
if errorlevel 1 start "yaya-server" /min "%PYW%" "C:\Users\SKDD\YayaGame\_server8124.py"
timeout /t 2 >nul
set "EDGE=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
if exist "%EDGE%" (
  start "" "%EDGE%" --use-fake-ui-for-media-stream "http://localhost:8124/index.html"
) else (
  start "" "http://localhost:8124/index.html"
)
