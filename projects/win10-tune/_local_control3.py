# -*- coding: utf-8 -*-
"""收尾对照：
  1) 本地健康机器的 Session Manager\\Power 耗时值（对比老机器 DeviceResumeTime=86227）
  2) 用英文关键词重解析 syspower.html（报告是英文的）
"""
import os
import re
import winreg

SHARE = '\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_reports'
HTML = os.path.join(SHARE, 'syspower.html')

print('=' * 76)
print('  [1] 本地健康机器 Session Manager\\Power')
print('=' * 76)
PATH = r'SYSTEM\CurrentControlSet\Control\Session Manager\Power'
KEYS = ['DeviceResumeTime', 'TotalResumeTime', 'TotalHibernateTime', 'HiberInitTime',
        'HiberHiberFileTime', 'HybridBootAnimationTime', 'WatchdogResumeTimeout',
        'POSTTime', 'BootmgrUserInputTime', 'FwPOSTTime', 'HiberbootEnabled']
try:
    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, PATH)
    got = {}
    for i in range(winreg.QueryInfoKey(k)[1]):
        n, d, _ = winreg.EnumValue(k, i)
        got[n] = d
    for n in KEYS:
        print('   %-28s = %s' % (n, got.get(n, '(不存在)')))
    winreg.CloseKey(k)
except OSError as e:
    print('   ', e)

print()
print('=' * 76)
print('  [2] syspower.html —— 英文关键词重解析')
print('=' * 76)
if not os.path.exists(HTML):
    print('   文件不存在:', HTML)
    raise SystemExit(0)

with open(HTML, 'r', encoding='utf-8', errors='replace') as f:
    raw = f.read()
text = re.sub(r'<script.*?</script>', ' ', raw, flags=re.S | re.I)
text = re.sub(r'<style.*?</style>', ' ', text, flags=re.S | re.I)
text = re.sub(r'<[^>]+>', '\n', text)
text = text.replace('&nbsp;', ' ').replace('&gt;', '>').replace('&lt;', '<').replace('&amp;', '&')
lines = [l.strip() for l in text.splitlines()]
lines = [l for l in lines if l]

# 找章节标题
print('   --- 章节标题（全大写或已知小节名）---')
for i, l in enumerate(lines):
    if l.isupper() and 3 < len(l) < 60:
        print('   [%4d] %s' % (i, l))

print()
print('   --- 含 device / resume / latency / driver / wake 的行 ---')
kw = re.compile(r'device|resume|latency|driver|wake|block|request|prevent|suspend', re.I)
seen = set()
for i, l in enumerate(lines):
    if kw.search(l) and l not in seen:
        seen.add(l)
        print('   [%4d] %s' % (i, l[:160]))

print()
print('   --- 最后 160 行（报告尾部通常有问题清单）---')
for l in lines[-160:]:
    print('   ', l[:160])
