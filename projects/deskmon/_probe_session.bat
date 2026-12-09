@echo off
chcp 936 >nul 2>&1
echo ==QWINSTA==
query session 2>&1
echo ==WHOAMI==
whoami
echo ==SESSION-OF-ME==
query user 2>&1
echo ==RESOLUTION==
wmic path Win32_VideoController get CurrentHorizontalResolution,CurrentVerticalResolution,Name /format:list 2>&1
echo ==EXPLORER==
tasklist /fi "imagename eq explorer.exe" /fo csv 2>&1
echo ==DONE==
