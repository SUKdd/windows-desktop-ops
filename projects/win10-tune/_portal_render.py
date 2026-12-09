# -*- coding: utf-8 -*-
"""
把门户页面"渲染后的文字"读出来：
  1) 用笔记本上的 Edge 无头模式跑 JS，抓渲染后的 DOM；
  2) 直接下载 a41.js，把它里面的中文文案全列出来。
"""
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

EDGES = [r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
         r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
         r'C:\Program Files (x86)\Microsoft\EdgeWebView\Application']

print('=' * 74)
print('【一】用 Edge 无头渲染页面')
print('=' * 74)
exe = None
for p in EDGES:
    if os.path.exists(p):
        exe = p
        break
print('Edge:', exe or '(没找到)')

if exe:
    prof = os.path.join(tempfile.gettempdir(), 'edge_portal')
    try:
        r = subprocess.run([exe, '--headless', '--disable-gpu', '--no-first-run',
                            '--disable-extensions', '--dump-dom',
                            '--virtual-time-budget=8000',
                            '--user-data-dir=' + prof,
                            'http://%s/' % HOST],
                           capture_output=True, timeout=90)
        dom = r.stdout.decode('utf-8', 'replace')
        if not dom.strip():
            dom = r.stdout.decode('gbk', 'replace')
        print('stdout %d 字节' % len(r.stdout))
        if r.stderr:
            print('stderr:', r.stderr.decode('gbk', 'replace')[:300])
        txt = re.sub(r'(?is)<script.*?</script>', ' ', dom)
        txt = re.sub(r'(?is)<style.*?</style>', ' ', txt)
        txt = re.sub(r'(?is)<br\s*/?>', '\n', txt)
        txt = re.sub(r'(?is)</(p|div|tr|li|td|h\d|span|label)>', '\n', txt)
        txt = re.sub(r'(?s)<[^>]+>', ' ', txt)
        txt = txt.replace('&nbsp;', ' ')
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        lines = [l for l in lines if not re.fullmatch(r'[\s\-_=·.,;:|\/\\]+', l)]
        print('--- 渲染后的可见文字 ---')
        for l in lines:
            print('   ', l)
    except Exception as e:
        print('Edge 渲染失败:', e)

print()
print('=' * 74)
print('【二】a41.js 里的中文文案')
print('=' * 74)
for name in ('a41.js', 'a43.js', 'a42.js'):
    try:
        req = urllib.request.Request('http://%s/%s' % (HOST, name),
                                     headers={'User-Agent': UA, 'Connection': 'close'})
        js = urllib.request.urlopen(req, timeout=15).read().decode('gbk', 'replace')
    except Exception as e:
        print('%s 取不到: %s' % (name, e))
        continue
    print('--- %s  %d 字节 ---' % (name, len(js)))
    strs = sorted(set(re.findall(r'[\u4e00-\u9fa5][\u4e00-\u9fa5，。；：、（）\w @\-]{2,80}', js)))
    for s in strs:
        print('    ', s)
    print()
