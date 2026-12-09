@echo off
chcp 936 >nul
schtasks /end /tn "DeskMonWeatherTest" >nul 2>&1
schtasks /delete /tn "DeskMonWeatherTest" /f >nul 2>&1
schtasks /create /tn "DeskMonWeatherTest" /tr "C:\Users\SKDD\weather_test.bat" /sc once /st 23:59 /it /f
schtasks /run /tn "DeskMonWeatherTest"
timeout /t 5 >nul
echo ---RESULT---
schtasks /query /tn "DeskMonWeatherTest" /v /fo list | findstr /i "Status Last Result"
echo ---PY---
wmic process where "Name='python.exe'" get ProcessId,CommandLine /format:list
