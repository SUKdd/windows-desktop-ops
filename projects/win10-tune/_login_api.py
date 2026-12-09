# -*- coding: utf-8 -*-
"""把登录页 JS 解开后，精确定位"官方登录往哪个接口、带哪些字段" """
import gzip
import io
import re
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

FILES = ['a41.js', 'a40.js', 'a43.js']


def grab(name):
    req = urllib.request.Request('http://%s/%s?version=1787560584826' % (HOST, name),
                                headers={'User-Agent': UA, 'Connection': 'close'})
    raw = urllib.request.urlopen(req, timeout=15).read()
    if raw[:2] == b'\x1f\x8b':
        raw = gzip.decompress(raw)
    try:
        return raw.decode('utf-8')
    except Exception:
        return raw.decode('gbk', 'replace')


PATS = [
    r"['\"][^'\"]*portal/login[^'\"]*",
    r"['\"][^'\"]*short_login[^'\"]*",
    r"['\"][^'\"]*drcom/login[^'\"]*",
    r"eportal\s*\+\s*[^;,)]{0,60}",
    r"path\s*\+\s*[^;,)]{0,60}",
    r"loginUrl[^;,)]{0,80}",
    r"Login_url[^;,)]{0,80}",
    r"url\s*:\s*[^,;]{0,90}login[^,;]{0,40}",
    r"\$\.ajax\([^)]{0,120}",
    r"getJSON[^;]{0,120}",
    r"login_method[^,;)]{0,60}",
    r"wlan_ac_name[^,;)]{0,60}",
    r"wlan_user_ip[^,;)]{0,60}",
]

for name in FILES:
    try:
        js = grab(name)
    except Exception as e:
        print('%s 取不到: %s' % (name, e))
        continue
    print('=' * 74)
    print('%s  解压后 %d 字符' % (name, len(js)))
    for p in PATS:
        hits = []
        for m in re.finditer(p, js, re.I | re.S):
            seg = re.sub(r'\s+', ' ', m.group(0)).strip()
            if seg and seg not in hits:
                hits.append(seg)
        if hits:
            print('   [%s]' % p)
            for h in hits[:6]:
                print('      %s' % h[:190])

    # 专门找 login 接口拼装处
    print('   --- 含 "login" 且含引号的片段（前 25 条） ---')
    seen = set()
    for m in re.finditer(r"[^'\"]{0,60}login[^'\"]{0,60}", js, re.I):
        seg = re.sub(r'\s+', ' ', m.group(0)).strip()
        if 6 < len(seg) < 160 and seg not in seen and ('/' in seg or 'url' in seg.lower() or 'ajax' in seg.lower()):
            seen.add(seg)
            print('      %s' % seg[:170])
        if len(seen) > 24:
            break
    print()
