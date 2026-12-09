# -*- coding: utf-8 -*-
"""把 syspower.html 里"状态转换明细表"（含 DriverInitDuration / WakeDuration）挖出来。"""
import os
import re

HTML = os.path.join('\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_reports', 'syspower.html')

with open(HTML, 'r', encoding='utf-8', errors='replace') as f:
    raw = f.read()
text = re.sub(r'<script.*?</script>', ' ', raw, flags=re.S | re.I)
text = re.sub(r'<style.*?</style>', ' ', text, flags=re.S | re.I)
text = re.sub(r'<[^>]+>', '\n', text)
text = (text.replace('&nbsp;', ' ').replace('&gt;', '>')
            .replace('&lt;', '<').replace('&amp;', '&'))
lines = [l.strip() for l in text.splitlines()]
lines = [l for l in lines if l]

print('总行数', len(lines))
for lo, hi, label in [(215, 340, '状态转换明细（含 DriverInitDuration/WakeDuration）'),
                      (1370, 1470, '第二段转换明细'),
                      (3740, 3830, '第三段转换明细'),
                      (4590, 4660, '第四段转换明细')]:
    print()
    print('=' * 76)
    print('  %s   [行 %d-%d]' % (label, lo, hi))
    print('=' * 76)
    for i in range(lo, min(hi, len(lines))):
        print('  [%4d] %s' % (i, lines[i][:150]))

print()
print('=' * 76)
print('  含 "Duration" 且带数字的行（找异常耗时）')
print('=' * 76)
for i, l in enumerate(lines):
    if re.search(r'(DriverInitDuration|WakeDuration|Duration|ResumeTime)', l):
        print('  [%4d] %s' % (i, l[:150]))
