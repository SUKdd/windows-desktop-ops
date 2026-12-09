# -*- coding: utf-8 -*-
"""把门户首页完整读一遍：既打印原文，也打印去掉标签后的可见文字。"""
import re
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

req = urllib.request.Request('http://%s/' % HOST,
                             headers={'User-Agent': UA, 'Connection': 'close'})
raw = urllib.request.urlopen(req, timeout=10).read()
html = raw.decode('gbk', 'replace')
print('原始 %d 字节 / %d 字符' % (len(raw), len(html)))
print('=' * 72)
print('【一】原文全文')
print('=' * 72)
print(html)
print()
print('=' * 72)
print('【二】去掉 script/style 后的可见文字')
print('=' * 72)
t = re.sub(r'(?is)<script.*?</script>', ' ', html)
t = re.sub(r'(?is)<style.*?</style>', ' ', t)
t = re.sub(r'(?is)<br\s*/?>', '\n', t)
t = re.sub(r'(?is)</(p|div|tr|li|td|h\d)>', '\n', t)
t = re.sub(r'(?s)<[^>]+>', '', t)
t = re.sub(r'&nbsp;', ' ', t)
t = re.sub(r'[ \t]+', ' ', t)
lines = [l.strip() for l in t.splitlines()]
lines = [l for l in lines if l]
print('\n'.join(lines) if lines else '(没有可见文字)')
print()
print('=' * 72)
print('【三】页面里所有带引号的 JS 变量（含中文的会原样可见）')
print('=' * 72)
for m in re.finditer(r"(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*'([^']{0,200})'", html):
    k, v = m.group(1), m.group(2)
    if v.strip():
        print('  %-14s = %s' % (k, v))
