# -*- coding: utf-8 -*-
"""
只读探测水星 YR1901G 路由器的管理界面：找到登录接口和可用页面。
先不改任何设置。
"""
import http.cookiejar
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

BASE = 'http://10.50.75.42'
cj = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36'


def get(path, timeout=8):
    req = urllib.request.Request(BASE + path, headers={'User-Agent': UA, 'Accept': '*/*'})
    try:
        with op.open(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return 0, ('ERR %s' % e).encode()


def txt(b):
    try:
        return b.decode('utf-8')
    except Exception:
        return b.decode('gbk', 'replace')


st, body = get('/')
print('=== GET / -> %s  %d 字节 ===' % (st, len(body)))
s = txt(body)
print(s[:1500])
print()

srcs = set(re.findall(r'(?:src|href)="([^"]+)"', s))
print('=== 页面引用的资源 ===')
for x in sorted(srcs):
    print('   ', x)
print()

print('=== 逐个探一下常见的入口 ===')
for p in ('/login.html', '/web/', '/frameset', '/cgi-bin/luci', '/cgi-bin/luci/',
          '/cgi-bin/luci/;stok=/login?form=login', '/login', '/index.html', '/help.html'):
    st, b = get(p)
    t = txt(b)
    flag = ''
    for k in ('cgi-bin', 'form=login', 'form=auth', 'password', 'stok', 'md5', 'rsa', 'encrypt'):
        if k in t.lower():
            flag += k + ' '
    print('   %-46s -> %s  %6d 字节  %s' % (p, st, len(b), flag))

print()
print('=== JS 里找登录接口 ===')
js_urls = [x for x in srcs if x.endswith('.js') or '.js?' in x]
for ju in js_urls[:6]:
    p = ju if ju.startswith('/') else '/' + ju
    st, b = get(p)
    t = txt(b)
    print('--- %s -> %s  %d 字节' % (p, st, len(b)))
    hits = []
    for m in re.finditer(r'[\'"]([^\'"]*(?:cgi-bin|form=|login|auth)[^\'"]*)[\'"]', t, re.I):
        u = m.group(1)
        if len(u) < 120:
            hits.append(u)
    for u in sorted(set(hits))[:25]:
        print('      ', u)
