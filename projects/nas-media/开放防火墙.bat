@echo off
chcp 65001 >nul
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo 需要管理员权限，正在请求提权…
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

echo 放行 TCP 8899（媒体库），仅限专用网络
netsh advfirewall firewall delete rule name="MediaBay 8899" >nul 2>&1
netsh advfirewall firewall add rule name="MediaBay 8899" dir=in action=allow protocol=TCP localport=8899 profile=private
if %errorlevel%==0 (echo 已添加。) else (echo 添加失败。)
echo.
echo 撤销：netsh advfirewall firewall delete rule name="MediaBay 8899"
pause
