@echo off
chcp 936 >nul
schtasks /delete /tn "DeskMonWeatherTest" /f
echo CLEANED
