# -*- coding: utf-8 -*-
"""解析老机器生成的 powercfg 报告，找出"哪个设备/驱动慢"。

报告在共享目录里，本地直接读：
  \\DESKTOP-HRJVEKE\更新改造\win10-tune\_reports\sleepstudy.xml
  \\DESKTOP-HRJVEKE\更新改造\win10-tune\_reports\syspower.html
"""
import os
import re
import xml.etree.ElementTree as ET

SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune\_reports'
XML = os.path.join(SHARE, 'sleepstudy.xml')
HTML = os.path.join(SHARE, 'syspower.html')


def strip_ns(t):
    return t.split('}')[-1]


print('=' * 76)
print('  sleepstudy.xml')
print('=' * 76)
if not os.path.exists(XML):
    print('  文件不存在:', XML)
else:
    print('  大小 %.0f KB' % (os.path.getsize(XML) / 1024.0))
    try:
        root = ET.parse(XML).getroot()
        print('  根元素:', strip_ns(root.tag))
        # 打印前 3 层结构
        def walk(node, depth=0, maxdepth=3):
            if depth > maxdepth:
                return
            tag = strip_ns(node.tag)
            attrs = {k: v for k, v in node.attrib.items()}
            kids = len(list(node))
            txt = (node.text or '').strip()
            if txt and len(txt) > 90:
                txt = txt[:90] + '...'
            print('  %s%s  (子元素 %d) %s %s' % ('  ' * depth, tag, kids, attrs or '', txt))
            if depth < maxdepth:
                for c in list(node)[:12]:
                    walk(c, depth + 1, maxdepth)
        walk(root)
    except Exception as e:
        print('  XML 解析失败:', e)
        with open(XML, 'r', encoding='utf-8', errors='replace') as f:
            head = f.read(3000)
        print(head[:3000])

print()
print('=' * 76)
print('  syspower.html —— 找"设备/恢复时间"相关的行')
print('=' * 76)
if not os.path.exists(HTML):
    print('  文件不存在:', HTML)
else:
    print('  大小 %.0f KB' % (os.path.getsize(HTML) / 1024.0))
    with open(HTML, 'r', encoding='utf-8', errors='replace') as f:
        raw = f.read()
    text = re.sub(r'<script.*?</script>', ' ', raw, flags=re.S | re.I)
    text = re.sub(r'<style.*?</style>', ' ', text, flags=re.S | re.I)
    text = re.sub(r'<[^>]+>', '\n', text)
    text = re.sub(r'&nbsp;', ' ', text)
    lines = [l.strip() for l in text.splitlines()]
    lines = [l for l in lines if l]
    print('  去标签后共 %d 行，先打印前 120 行:' % len(lines))
    for l in lines[:120]:
        print('   ', l[:150])
    print()
    print('  --- 含关键词的行（设备/恢复/延迟/耗电）---')
    kw = re.compile(r'设备|恢复|延迟|唤醒|耗电|驱动|睡眠|时间|毫秒|秒')
    for l in lines:
        if kw.search(l) and len(l) > 3:
            print('   ', l[:170])
