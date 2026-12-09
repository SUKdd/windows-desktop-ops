# -*- coding: utf-8 -*-
"""给 .ps1 补 UTF-8 BOM（PS 5.1 否则按 GBK 读，中文全乱、报一堆假语法错）。
用法: python prep_ps1.py a.ps1 [b.ps1 ...]
"""
import io, sys, os

def fix(path):
    with open(path, 'rb') as f:
        raw = f.read()
    if raw.startswith(b'\xef\xbb\xbf'):
        print('  已有 BOM:', os.path.basename(path))
        return
    try:
        txt = raw.decode('utf-8')
        enc = 'utf-8'
    except UnicodeDecodeError:
        txt = raw.decode('gbk', 'replace')
        enc = 'gbk'
    with open(path, 'wb') as f:
        f.write(b'\xef\xbb\xbf' + txt.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8'))
    print('  已补 BOM (%s -> utf-8-bom, CRLF):' % enc, os.path.basename(path))

for p in sys.argv[1:]:
    fix(p)
