@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 双机协同控制台启动中…
start "" /min cmd /c "timeout /t 3 >nul & start "" http://127.0.0.1:8765/"
"C:\ProgramData\anaconda3\python.exe" duo_hub.py --port 8765
pause
