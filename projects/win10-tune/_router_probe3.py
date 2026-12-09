# -*- coding: utf-8 -*-
"""第三轮：只拉 JS 和语言包，看这固件到底有没有 IPTV/VLAN/桥接 这类设置项（不需要登录）"""
import http.cookiejar
import re
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://10.50.75.42'
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36'


def get(path):
    req = urllib.request.Request(BASE + path, headers={'User-Agent': UA, 'Referer': BASE + '/'})
    try:
        with op.open(req, timeout=12) as r:
            return r.read()
    except Exception as e:
        return b''


def txt(b):
    try:
        return b.decode('utf-8')
    except Exception:
        return b.decode('gbk', 'replace')


FILES = [
    '/web-static/dynaform/menu.js',
    '/web-static/dynaform/optionsSet.js',
    '/web-static/dynaform/settings.js',
    '/web-static/language/cn/str.js',
    '/web-static/dynaform/uci.js',
    '/web-static/dynaform/api.js',
]
KEYS = ['iptv', 'vlan', '802.1q', '桥接', '中继', 'ap模式', '上网方式', '认证', '校园', 'iptv',
        'opmode', 'bridge', 'relay', 'tag', 'cos', 'vlanid', 'wired', 'wan', 'lan']

data = {}
for f in FILES:
    b = get(f)
    t = txt(b)
    data[f] = t
    print('=== %s -> %d 字节' % (f, len(b)))
    found = []
    for k in KEYS:
        n = len(re.findall(re.escape(k), t, re.I))
        if n:
            found.append('%s×%d' % (k, n))
    print('    命中:', ' '.join(found) if found else '（无）')

print()
print('############ IPTV / VLAN 相关上下文 ############')
for f, t in data.items():
    for m in re.finditer(r'(?i)(iptv|vlan|802\.1q|桥接|中继模式|ap模式)', t):
        a = max(0, m.start() - 90)
        seg = t[a:m.end() + 90].replace('\r', ' ').replace('\n', ' ')
        print('  [%s] …%s…' % (f.split('/')[-1], seg))
        print()
