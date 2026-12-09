# -*- coding: utf-8 -*-
"""把门户页面渲染后的链接和按钮文案列出来（找自助服务/解绑入口）"""
import os
import re
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
EDGE = r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe'

prof = os.path.join(tempfile.gettempdir(), 'edge_portal2')
r = subprocess.run([EDGE, '--headless', '--disable-gpu', '--no-first-run',
                    '--disable-extensions', '--dump-dom',
                    '--virtual-time-budget=9000',
                    '--user-data-dir=' + prof,
                    'http://%s/' % HOST],
                   capture_output=True, timeout=90)
dom = r.stdout.decode('utf-8', 'replace')
if not dom.strip():
    dom = r.stdout.decode('gbk', 'replace')
print('DOM %d 字节' % len(dom))

print()
print('=== 所有链接 ===')
for m in re.finditer(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', dom, re.S | re.I):
    href = m.group(1)
    text = re.sub(r'<[^>]+>', '', m.group(2))
    text = re.sub(r'\s+', ' ', text).strip()
    print('  %-62s  %s' % (href[:62], text[:40]))

print()
print('=== 所有 onclick / 跳转目标 ===')
for m in sorted(set(re.findall(r'(?:location\.href|open|src)\s*=\s*["\']([^"\']{4,120})["\']', dom))):
    print('  ', m)

print()
print('=== 含"自助|认证|解绑|绑定|设备|服务|办理"的文本片段 ===')
for m in re.finditer(r'[^<>]{0,60}(?:自助|解绑|绑定|设备管理|服务|办理|认证)[^<>]{0,80}', dom):
    s = re.sub(r'\s+', ' ', m.group(0)).strip()
    if len(s) > 4:
        print('  ', s[:140])
