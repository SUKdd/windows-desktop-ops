# -*- coding: utf-8 -*-
"""生成桌面一键启动 DeskMon（GBK+CRLF）。"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
DESKTOP = os.path.join(os.path.expanduser('~'), 'Desktop')
PY = r'C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\pythonw.exe'
PY_CONSOLE = r'C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\python.exe'
GUI = os.path.join(HERE, 'deskmon_gui.py')
DEST = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.join(os.path.expanduser('~'), 'AppData', 'Local'), 'DeskMon')
START_VBS = os.path.join(DEST, 'start_deskmon.vbs')
URL = 'http://127.0.0.1:8777/'

bat = r'''@echo off
chcp 936 >nul
title DeskMon 一键启动
setlocal

set "PYW={pyw}"
set "PYC={pyc}"
set "GUI={gui}"
set "START_VBS={vbs}"
set "URL={url}"

echo ============================================
echo   DeskMon 一键启动
echo ============================================
echo.

rem ---- 1. 若看板服务没在跑，先拉起服务 + 隧道 ----
curl -sf -m 2 -o NUL http://127.0.0.1:8777/health
if errorlevel 1 (
  echo   [1/3] 看板服务未运行，正在启动...
  if exist "%START_VBS%" (
    wscript //B "%START_VBS%"
    timeout /t 3 /nobreak >nul
  ) else (
    echo   [!] 未找到已部署服务，尝试直接启动...
    start "" /B "%PYC%" "{dest}\deskmon_server.py"
    timeout /t 2 /nobreak >nul
  )
) else (
  echo   [1/3] 看板服务已在运行
)

rem ---- 2. 打开原生图形界面 ----
echo   [2/3] 打开 DeskMon 图形界面...
start "" "%PYW%" "%GUI%"

rem ---- 3. 顺带打开网页看板 ----
echo   [3/3] 打开网页看板...
start "" "%URL%"

echo.
echo   已完成。关闭图形界面窗口即可退出（服务会继续在后台跑）。
timeout /t 2 >nul
exit /b 0
'''.format(pyw=PY, pyc=PY_CONSOLE, gui=GUI, vbs=START_VBS, url=URL, dest=DEST)

targets = [
    os.path.join(DESKTOP, '一键启动DeskMon.bat'),
    os.path.join(HERE, '一键启动DeskMon.bat'),
]
for t in targets:
    with open(t, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(bat)
    print('写入:', t)

# 额外做一个无控制台闪窗的 VBS（双击体验更干净）；纯 ASCII 注释，避免编码问题
vbs = '''Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
url = "{url}"
gui = "{gui}"
pyw = "{pyw}"
startVbs = "{vbs}"

alive = False
Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
On Error Resume Next
http.setOption 2, 13056
http.open "GET", "http://127.0.0.1:8777/health", False
http.setTimeouts 1500, 1500, 1500, 1500
http.send
If Err.Number = 0 Then
  If http.status = 200 Then alive = True
End If
On Error Goto 0

If Not alive Then
  If fso.FileExists(startVbs) Then
    sh.Run """" & startVbs & """", 0, False
    WScript.Sleep 3500
  End If
End If

sh.Run """" & pyw & """ """ & gui & """", 0, False
sh.Run """" & url & """", 1, False
'''.format(url=URL, gui=GUI, pyw=PY, vbs=START_VBS)

vbs_targets = [
    os.path.join(DESKTOP, '一键启动DeskMon.vbs'),
    os.path.join(HERE, '一键启动DeskMon.vbs'),
]
for t in vbs_targets:
    with open(t, 'w', encoding='ascii', newline='\r\n') as f:
        f.write(vbs)
    print('写入:', t)
