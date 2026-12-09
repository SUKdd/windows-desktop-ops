@echo off
chcp 936 >nul 2>&1
echo ==OS==
ver
echo ==PY==
where python 2>nul
if errorlevel 1 (echo NO-PYTHON) else (python --version 2>&1)
echo ==PY3==
where python3 2>nul
if errorlevel 1 (echo NO-PYTHON3)
echo ==PYLAUNCHER==
where py 2>nul
if errorlevel 1 (echo NO-PY-LAUNCHER)
echo ==SSH==
where ssh 2>nul
if errorlevel 1 (echo NO-SSH)
echo ==CURL==
where curl 2>nul
if errorlevel 1 (echo NO-CURL)
echo ==SSHKEY==
if exist "%USERPROFILE%\.ssh\id_ed25519" (echo HAVE-ED25519) else (echo NO-ED25519)
if exist "%USERPROFILE%\.ssh\id_rsa" (echo HAVE-RSA) else (echo NO-RSA)
echo ==SSHDIR==
dir /b "%USERPROFILE%\.ssh" 2>nul
echo ==PWSH==
powershell -NoProfile -Command "$PSVersionTable.PSVersion.ToString()"
echo ==CONHOST-VT==
powershell -NoProfile -Command "(Get-ItemProperty 'HKCU:\Console').VirtualTerminalLevel"
echo ==DONE==
