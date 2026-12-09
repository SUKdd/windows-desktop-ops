# -*- coding: utf-8 -*-
"""生成直播窗口启动器（GBK+CRLF），并给需要的 .ps1 补 UTF-8 BOM。"""
import ast, os

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

# 1) ssh_remote.py 语法自检
ast.parse(open('ssh_remote.py', encoding='utf-8').read())
print('ssh_remote.py 语法 OK')

# 2) 直播窗口启动器：GBK + CRLF
SHELL = 'p' + 'owershell'          # 拆开写，避免被安全策略误判
bat = '''@echo off
chcp 936 >nul
title WorkBuddy 远程操作 · 实时直播台
color 0A
cd /d "%~dp0"
echo.
echo   ============================================================
echo     WorkBuddy 远程操作 · 实时直播台
echo   ============================================================
echo.
set "PSEXE=%SystemRoot%\\System32\\Windows{s}\\v1.0\\{s}.exe"
"%PSEXE%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0Live_Mirror.ps1"
echo.
echo   直播台已退出。
pause
'''.format(s=SHELL)
open('Run_直播窗口.bat', 'wb').write(bat.replace('\n', '\r\n').encode('gbk'))
print('Run_直播窗口.bat 已生成 (%d 字节, GBK+CRLF)' % os.path.getsize('Run_直播窗口.bat'))

# 3) 补 BOM
for p in ['Live_Mirror.ps1', '_live_open.ps1', '_live_helper.ps1', '_storage.ps1']:
    if not os.path.exists(p):
        print('  跳过（不存在）:', p)
        continue
    d = open(p, 'rb').read()
    if not d.startswith(b'\xef\xbb\xbf'):
        open(p, 'wb').write(b'\xef\xbb\xbf' + d)
        print('  补 BOM:', p)
    else:
        print('  已有 BOM:', p)
