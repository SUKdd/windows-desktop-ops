@echo off
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.ProcessId.ToString() + ' ' + $_.CommandLine }"
echo ---
powershell -NoProfile -Command "Get-Process python -ErrorAction SilentlyContinue | ForEach-Object { $_.Id.ToString() + '|' + $_.MainWindowTitle }"
echo PROC_DONE
