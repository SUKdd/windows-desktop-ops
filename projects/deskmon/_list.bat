@echo off
chcp 936 >nul 2>&1
echo ==DESKTOP==
dir /b "%USERPROFILE%\Desktop\*.bat" 2>nul
echo ==DESKTOP-ALL==
dir "%USERPROFILE%\Desktop" 2>nul | findstr /i "bat DeskMon deskmon"
echo ==DESKMON-DIR==
dir "%USERPROFILE%\DeskMon" 2>nul
echo ==HEALTH==
curl -sf -m 6 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 (echo HEALTH-FAIL) else (echo HEALTH-OK)
echo ==DONE==
