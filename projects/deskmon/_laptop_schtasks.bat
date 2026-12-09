@echo off
chcp 936 >nul
schtasks /create /tn "DeskMonWeatherTest" /tr "C:\Users\SKDD\Desktop\????-DeskMon.bat" /sc once /st 23:59 /it /f
schtasks /run /tn "DeskMonWeatherTest"
timeout /t 4 >nul
schtasks /query /tn "DeskMonWeatherTest" /v /fo list | findstr /i "Status Last Result Task To Run"
wmic process where "Name='python.exe'" get ProcessId,CommandLine /format:list
