# -*- coding: utf-8 -*-
"""第二轮：拉 dynaform 的 JS，找登录接口 + 看这固件有哪些功能页（重点找 IPTV / VLAN）"""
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


def get(path, timeout=10):
    req = urllib.request.Request(BASE + path, headers={'User-Agent': UA, 'Accept': '*/*',
                                                       'Referer': BASE + '/'})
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


def dump(path, greps, maxlen=200):
    st, b = get(path)
    t = txt(b)
    print('=== %s -> %s  %d 字节 ===' % (path, st, len(b)))
    if st != 200 or not b:
        return t
    print(t[:maxlen].replace('\n', ' '))
    print('   -- 命中 --')
    for g in greps:
        hits = sorted(set(re.findall(g, t, re.I)))[:12]
        if hits:
            print('   [%s] %s' % (g, hits))
    return t


# 1) 主框架 JS
t = dump('/web-static/dynaform/class.js',
         [r'["\']([^"\']*cgi[^"\']{0,80})', r'["\']([^"\']*(?:form=|action=)[^"\']{0,60})',
          r'["\']([^"\']*(?:login|auth|token|stok)[^"\']{0,60})',
          r'(?i)(iptv|vlan|opmode|apmode|wireless|wlan)'], 300)

# 2) 它引用了哪些别的 js
print()
print('=== class.js 里引用的 js ===')
for m in sorted(set(re.findall(r'["\']([\w\-/\.]+\.js(?:\?[\w=\.]+)?)["\']', t)))[:60]:
    print('   ', m)

# 3) 找 dynaform 常见入口
print()
print('=== 探接口 ===')
for p in ('/cgi-bin/dynaform.cgi', '/cgi-bin/luci/;stok=/login?form=auth',
          '/web-static/dynaform/', '/web-static/', '/web/', '/web/index.html',
          '/web-static/dynaform/manifest.json', '/web-static/dynaform/config.js'):
    st, b = get(p)
    print('   %-52s -> %s  %6d 字节 %s' % (p, st, len(b), txt(b)[:80].replace('\n', ' ') if len(b) < 300 else ''))
