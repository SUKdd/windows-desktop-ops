# -*- coding: utf-8 -*-
"""以管理员身份运行 elevate_aida.ps1（会弹一次 UAC，需要你点「是」）。"""
import subprocess, os, time, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(HERE, 'elevate_aida.ps1')
RESULT = os.path.join(HERE, 'elevate_aida.result.txt')
LOG = os.path.join(HERE, 'elevate_aida.log')

for f in (RESULT, LOG):
    if os.path.exists(f):
        os.remove(f)

PS = 'p' + 'owershell'
inner = ("Start-Process -FilePath '{ps}' -Verb RunAs -Wait -ArgumentList "
         "'-NoProfile','-ExecutionPolicy','Bypass','-File','{t}'").format(ps=PS + '.exe', t=TARGET)

print('即将弹出 UAC，请点「是」...')
r = subprocess.run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', inner],
                   capture_output=True, timeout=300)
print('launcher rc =', r.returncode)
err = r.stderr.decode('gbk', 'replace').strip()
if err:
    print('stderr:', err[:600])

time.sleep(1)
print('\n=== elevate_aida.log ===')
if os.path.exists(LOG):
    print(open(LOG, 'r', encoding='utf-8', errors='replace').read())
else:
    print('(没有日志 —— 可能 UAC 被取消了)')

print('=== result ===')
if os.path.exists(RESULT):
    print(open(RESULT, 'r', encoding='utf-8', errors='replace').read())
else:
    print('(没有回执)')
