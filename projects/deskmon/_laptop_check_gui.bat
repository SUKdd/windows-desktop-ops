@echo off
chcp 936 >nul
wmic process where "Name='python.exe'" get ProcessId,CommandLine /format:list
echo ---LOG---
if exist C:\Users\SKDD\DeskMon\gui_weather_stderr.log type C:\Users\SKDD\DeskMon\gui_weather_stderr.log
echo ---STDOUT---
if exist C:\Users\SKDD\DeskMon\gui_weather_stdout.log type C:\Users\SKDD\DeskMon\gui_weather_stdout.log
echo ---STDERR2---
if exist C:\Users\SKDD\DeskMon\gui_stderr.log type C:\Users\SKDD\DeskMon\gui_stderr.log
echo ---STDOUT2---
if exist C:\Users\SKDD\DeskMon\gui_stdout.log type C:\Users\SKDD\DeskMon\gui_stdout.log
