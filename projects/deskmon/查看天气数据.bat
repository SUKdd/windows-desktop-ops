@echo off
chcp 936 >nul
title 天气网页版
echo 正在打开天气数据（JSON）与主看板...
start "" http://127.0.0.1:8777/weather
timeout /t 1 >nul
start "" http://127.0.0.1:8777/
timeout /t 1 >nul
