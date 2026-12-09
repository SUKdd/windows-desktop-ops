@echo off
> C:\Users\SKDD\_diag3_out.txt echo STEP1
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\SKDD\_diag3.ps1" 2>> C:\Users\SKDD\_diag3_out.txt
>> C:\Users\SKDD\_diag3_out.txt echo RC=%errorlevel%
