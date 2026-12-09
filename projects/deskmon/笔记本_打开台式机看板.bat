@echo off
chcp 936 >nul
title 台式机传感器看板
echo 正在打开台式机传感器看板 ...
start "" "http://127.0.0.1:8777/"
echo.
echo 如果浏览器显示打不开，说明台式机上的 DeskMon 服务没在跑，
echo 或者两台机器不在同一个网络里。
timeout /t 3 >nul
