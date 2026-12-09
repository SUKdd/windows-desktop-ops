@echo off
chcp 65001 >nul
cd /d "%~dp0"
title MediaBay
"C:\ProgramData\anaconda3\python.exe" "%~dp0start_all.py"
pause
