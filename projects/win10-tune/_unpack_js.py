# -*- coding: utf-8 -*-
"""
把登录页的 JS 解开：a41.js 等可能是 gzip/deflate 压缩再混淆。
解开后找真正的登录接口和字段（浏览器登录用的那一个）。
"""
import gzip
import io
import re
import sys
import urllib.request
import zlib

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

FILES = ['a41.js', 'a40.js', 'a42.js', 'a43.js', 'a75.js', 'a79.js',
         'eportal/public/pageAsset/js/all.js', 'eportal/public/pageAsset/js/pc.js']


def get(path):
    req = urllib.request.Request('http://%s/%s?version=1787560584826' % (HOST, path),
                                 headers={'User-Agent': UA, 'Connection': 'close'})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()
    except Exception as e:
        return 0, str(e).encode()


def try_decode(raw):
    """返回 (方法, 文本) 列表：原样 / gzip / zlib / raw-deflate"""
    outs = []
    outs.append(('raw', raw))
    for name, fn in (('gzip', lambda b: gzip.decompress(b)),
                     ('zlib', lambda b: zlib.decompress(b)),
                     ('rawdeflate', lambda b: zlib.decompress(b, -15))):
        try:
            outs.append((name, fn(raw)))
        except Exception:
            pass
    return outs


PAT = ['Action', 'login', 'DDDDD', '0MKKey', 'wlanuserip', 'wlanacname', 'upass',
       'j_username', 'callback', 'eportal', 'drcom', 'Portal', 'acs', 'ACSetting']

for f in FILES:
    st, raw = get(f)
    print('=' * 74)
    print('%-46s HTTP %s  %d 字节' % (f, st, len(raw)))
    if not raw or st != 200:
        print('   ', raw[:120])
        continue
    print('   头 16 字节:', raw[:16].hex(' '), repr(raw[:16]))
    best = None
    for name, data in try_decode(raw):
        try:
            t = data.decode('utf-8')
        except Exception:
            try:
                t = data.decode('gbk', 'replace')
            except Exception:
                t = data.decode('latin-1', 'replace')
        hits = sum(1 for p in PAT if p in t)
        print('   [%s] %d 字节 解出文本, 命中 %d 个关键字' % (name, len(data), hits))
        if best is None or hits > best[1]:
            best = (name, hits, t)
    if best and best[1] > 0:
        print('   >>> 用 [%s] 解出的内容里找接口：' % best[0])
        t = best[2]
        for p in ('Action', 'login', 'DDDDD', '0MKKey', 'wlanuserip', 'wlanacname',
                  'ACSetting', 'drcom'):
            for m in re.finditer(re.escape(p), t, re.I):
                a = max(0, m.start() - 80)
                seg = t[a:m.end() + 110].replace('\r', ' ').replace('\n', ' ')
                print('      …%s…' % seg[:200])
                break
        # 把所有像 URL 的片段列出来
        print('   >>> 像接口路径的片段:')
        for u in sorted(set(re.findall(r'["\']([\w\-/\.]*(?:Login|login|drcom|eportal|Action)[\w\-/\.\?=&%]*)["\']', t)))[:25]:
            print('      ', u)
