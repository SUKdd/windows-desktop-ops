@echo off
chcp 936 >nul
echo ---PYTHON---
tasklist /FI "IMAGENAME eq python.exe" /FO CSV
echo ---CMD---
tasklist /FI "IMAGENAME eq cmd.exe" /FO CSV
echo ---HEALTH---
curl -sf -m 3 http://127.0.0.1:8777/health
echo.
