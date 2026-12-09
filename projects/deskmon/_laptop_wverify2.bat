@echo off
chcp 936 >nul
echo ---PROC---
wmic process where "Name='python.exe'" get ProcessId,SessionId,CommandLine /format:list
echo ---STDERR---
type C:\Users\SKDD\DeskMon\gui_weather_stderr.log 2>nul
echo ---STDOUT---
type C:\Users\SKDD\DeskMon\gui_weather_stdout.log 2>nul
