@echo off
chcp 936 >nul
echo ===TASK===
schtasks /query /tn "DeskMonWeatherTest" /v /fo list
echo ===RUN AGAIN===
schtasks /run /tn "DeskMonWeatherTest"
timeout /t 6 >nul
echo ===TASK2===
schtasks /query /tn "DeskMonWeatherTest" /v /fo list
echo ===PY===
wmic process get ProcessId,Name,CommandLine /format:csv | findstr /i "python"
echo ===DESKTOP BATS===
dir /b C:\Users\SKDD\Desktop\*.bat
echo ===TEST BAT EXISTS===
if exist C:\Users\SKDD\weather_test.bat (echo YES) else (echo NO)
