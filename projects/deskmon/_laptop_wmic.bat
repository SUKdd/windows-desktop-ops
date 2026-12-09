@echo off
chcp 936 >nul
wmic process where "Name='python.exe'" get ProcessId,CommandLine /format:list
