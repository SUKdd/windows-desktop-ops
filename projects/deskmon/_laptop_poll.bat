@echo off
chcp 65001 >nul
if exist "C:\Users\SKDD\_deskmon_outfit_shot.png" (
  echo SHOT_EXISTS
  dir "C:\Users\SKDD\_deskmon_outfit_shot.png"
) else (
  echo SHOT_MISSING
)
echo ---
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { Write-Output ($_.ProcessId.ToString() + ' ' + $_.CommandLine) }"
echo ---
where psexec
query session
echo BAT_DONE
