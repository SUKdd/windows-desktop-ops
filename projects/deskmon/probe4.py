# -*- coding: utf-8 -*-
"""1) 本机是否管理员  2) ini 里 HTM/CSV 日志、SensorPanel、外部应用的键  3) ini 是否被 AIDA64 反复改写"""
import subprocess, re, os, time, ctypes

PS = 'p' + 'owershell'
INI = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.ini'

print('=== 管理员？ ===')
r = subprocess.run([PS, '-NoProfile', '-Command',
                    "(New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent()))"
                    ".IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)"],
                   capture_output=True)
print('IsInRole(Administrator) =', r.stdout.decode('gbk', 'replace').strip())

print('\n=== whoami /groups 关键行 ===')
r = subprocess.run(['whoami', '/groups'], capture_output=True)
o = r.stdout.decode('gbk', 'replace')
for ln in o.splitlines():
    if 'Administrators' in ln or '管理员' in ln or 'High' in ln or '强制' in ln:
        print('  ', ln.strip())

print('\n=== ini 是否可写 ===')
print('  存在:', os.path.exists(INI), ' 可写:', os.access(INI, os.W_OK))
st = os.stat(INI)
print('  mtime', time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime)), 'size', st.st_size)

print('\n=== ini 里与「日志 / 面板 / 外部」相关的键 ===')
raw = open(INI, 'rb').read()
try:
    txt = raw.decode('gbk')
except UnicodeDecodeError:
    txt = raw.decode('latin-1')
sec = None
for ln in txt.splitlines():
    s = ln.strip()
    if not s:
        continue
    if s.startswith('[') and s.endswith(']'):
        sec = s
        continue
    if '=' not in s:
        continue
    k, v = s.split('=', 1)
    if re.search(r'(HTM|CSV|Log|SensorPanel|OSD|External|Remote|Port|HTMLog|Panel|AutoStart|TrayIcon|Minimize)',
                 k, re.I) and len(v) < 400:
        print('  %-34s = %s' % (k, v))

print('\n=== 观察 ini 是否被自动改写（等 25 秒）===')
s1 = os.stat(INI)
time.sleep(25)
s2 = os.stat(INI)
print('  mtime 变化:', s1.st_mtime != s2.st_mtime, ' size', s1.st_size, '->', s2.st_size)

print('\n=== AIDA64 是否以管理员运行（看能否读到 Path）===')
r = subprocess.run([PS, '-NoProfile', '-Command',
                    "(Get-Process aida64).Path; (Get-CimInstance Win32_Process -Filter \"Name='aida64.exe'\").CommandLine"],
                   capture_output=True)
print(r.stdout.decode('gbk', 'replace').strip() or '(读不到)')
