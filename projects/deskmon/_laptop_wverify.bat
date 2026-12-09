@echo off
chcp 936 >nul
echo ---GUI PROC---
wmic process where "Name='python.exe'" get ProcessId,SessionId,CommandLine /format:list
echo ---DESKTOP---
dir /b C:\Users\SKDD\Desktop\*??*.bat
dir /b C:\Users\SKDD\Desktop\*DeskMon*.bat
dir /b C:\Users\SKDD\Desktop\*???*.bat
