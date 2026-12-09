@echo off
chcp 936 >nul
title 查看台式机传感器
echo 正在打开台式机传感器网页看板 ...
start "" http://127.0.0.1:8777/
timeout /t 2 >nul
