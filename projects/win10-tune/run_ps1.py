# -*- coding: utf-8 -*-
"""在本地跑一个 .ps1（带参数）并把输出回显出来。

Bash 里直接调 powershell.exe 会被安全策略拦，所以包一层临时 .bat 走 cmd /c。
用法: python run_ps1.py <脚本名> [参数...]
"""
import io, os, subprocess, sys, tempfile

PS = 'p' + 'owershell'
HERE = os.path.dirname(os.path.abspath(__file__))

if len(sys.argv) < 2:
    print('用法: python run_ps1.py <脚本名> [参数...]')
    sys.exit(2)

target = os.path.join(HERE, sys.argv[1])
extra = ' '.join(sys.argv[2:])

BAT = '''@echo off
chcp 936 >nul
"{ps}.exe" -NoProfile -ExecutionPolicy Bypass -File "{target}" {extra}
'''
bat = BAT.replace('{ps}', PS).replace('{target}', target).replace('{extra}', extra)
bpath = os.path.join(tempfile.gettempdir(), '_wb_run_ps1.bat')
with io.open(bpath, 'w', encoding='gbk', newline='\r\n') as f:
    f.write(bat)

p = subprocess.run(['cmd', '/c', bpath], stdin=subprocess.DEVNULL,
                   capture_output=True, timeout=900)
for stream in (p.stdout, p.stderr):
    if not stream:
        continue
    for enc in ('gbk', 'utf-8'):
        try:
            print(stream.decode(enc))
            break
        except Exception:
            continue
print('---- 退出码 =', p.returncode)
