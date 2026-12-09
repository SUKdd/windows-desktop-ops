# -*- coding: utf-8 -*-
import re, ssl, sys
from urllib.request import Request, urlopen
ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}
def get(u):
    try:
        r = urlopen(Request(u, headers=UA), timeout=25, context=ctx)
        return r.read().decode('utf-8', 'replace')
    except Exception as e:
        return 'ERR:' + str(e)
targets = [
    ('WPS 官网下载页', 'https://pc.wps.cn/'),
    ('WPS 静态下载页', 'https://app.static-wps.cn/download.html'),
    ('FreeOffice 下载页', 'https://www.freeoffice.com/zh/download/applications'),
    ('LibreOffice 下载页', 'https://zh-cn.libreoffice.org/download/download-libreoffice/'),
]
for name, u in targets:
    html = get(u)
    print('=' * 70)
    print(name, ' -> ', u)
    if html.startswith('ERR:'):
        print('  ', html); continue
    print('   页面长度', len(html))
    hits = set()
    for m in re.finditer(r'https?://[^\s"\'<>()\\]+', html):
        s = m.group(0)
        if re.search(r'\.(exe|msi|dmg|zip|7z|tar\.gz)(\?|$)', s, re.I) or 'download' in s.lower():
            hits.add(s)
    for s in sorted(hits)[:40]:
        print('   ', s)
    if not hits:
        print('    （没找到下载直链，页面可能是 JS 渲染）')
