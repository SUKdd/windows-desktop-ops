@echo off
chcp 936 >nul
title 妹妹的游戏
set "PYW=C:\Program Files\Python312\pythonw.exe"
if not exist "%PYW%" set "PYW=pythonw"
netstat -ano | findstr /c::8124 >nul 2>&1
if errorlevel 1 start "yaya-server" /min "%PYW%" "C:\Users\SKDD\YayaGame\_server8124.py"
timeout /t 2 >nul
start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --use-fake-ui-for-media-stream "http://localhost:8124/index.html"
