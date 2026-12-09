# -*- coding: utf-8 -*-
"""
关键一步：AC 名称（wlanacname，本环境实测是 CCLGXYW-D05-ME60-B）客户端怎么拿到？
查三处：门户首页的 Cookie / loadConfig 返回 / 登录页 JS 里 term.wlanacname 的来源。
"""
import gzip
import http.cookiejar
import json
import re
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
ACNAME_RE = r'CCLGXYW[\w\-]*'


def fetch(url, cookiejar=None, timeout=12):
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cookiejar)) if cookiejar \
        else urllib.request.build_opener()
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Connection': 'close'})
    try:
        with op.open(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.getheaders()), op
    except Exception as e:
        return 0, str(e).encode(), {}, op


print('=' * 74)
print('【1】门户首页的响应头 / Cookie（AC 可能把 wlanacname 放在 Cookie 里）')
print('=' * 74)
cj = http.cookiejar.CookieJar()
st, body, hdrs, op = fetch('http://%s/' % HOST, cj)
print('   HTTP', st)
for k, v in hdrs.items():
    if k.lower() in ('set-cookie', 'location', 'server', 'x-powered-by'):
        print('   %s: %s' % (k, v))
print('   CookieJar:')
for c in cj:
    print('      %-20s = %s' % (c.name, c.value))
b = body.decode('gbk', 'replace')
m = re.search(ACNAME_RE, b)
print('   页面里出现 AC 名:', m.group(0) if m else '没有')

print()
print('=' * 74)
print('【2】loadConfig 里有没有 AC 名称/接入信息')
print('=' * 74)
q = urllib.parse.urlencode({'callback': 'dr1003', 'jsVersion': '4.X'})
for path in ('/eportal/portal/page/loadConfig', '/eportal/portal/loadConfig'):
    st, body, hdrs, _ = fetch('http://%s:801%s?%s' % (HOST, path, q))
    t = body.decode('utf-8', 'replace')
    print('   %s -> HTTP %s  %d 字节' % (path, st, len(body)))
    m = re.search(ACNAME_RE, t)
    if m:
        print('      ★ 里面有 AC 名:', m.group(0))
    for k in ('wlanacname', 'ac_name', 'acname', 'wlan_ac', 'nasname', 'basname', 'gw_id'):
        mm = re.search(k + r'["\']?\s*[:=]\s*["\']?([^"\',;}]{0,60})', t, re.I)
        if mm:
            print('      命中 %-12s %s' % (k, mm.group(1)))
    if st == 200 and len(body) > 200:
        print('      片段:', t[:200].replace('\n', ' '))

print()
print('=' * 74)
print('【3】登录页 JS 里 term.wlanacname 是怎么来的')
print('=' * 74)
req = urllib.request.Request('http://%s/a41.js?version=1787560584826' % HOST,
                             headers={'User-Agent': UA, 'Connection': 'close'})
raw = urllib.request.urlopen(req, timeout=15).read()
if raw[:2] == b'\x1f\x8b':
    raw = gzip.decompress(raw)
js = raw.decode('utf-8', 'replace')
for pat in (r'.{180}wlanacname.{120}', r'.{120}getQueryString\([^)]{0,120}\).{60}'):
    for m in list(re.finditer(pat, js, re.S))[:6]:
        seg = re.sub(r'\s+', ' ', m.group(0)).strip()
        print('   …%s…' % seg[:280])
        print()
print('   JS 里出现 AC 名的次数:', len(re.findall(ACNAME_RE, js)))
