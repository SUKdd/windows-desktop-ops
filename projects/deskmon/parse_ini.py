# -*- coding: utf-8 -*-
"""解析 aida64.ini，找出「传感器日志 / 远程 / 外部应用」相关的配置项。"""
import io, re, sys

INI = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.ini'
raw = open(INI, 'rb').read()
print('文件大小', len(raw), '前 4 字节', raw[:4])
txt = None
for enc in ('utf-8-sig', 'gbk', 'latin-1'):
    try:
        txt = raw.decode(enc)
        print('采用编码:', enc, ' 行数', txt.count('\n'))
        break
    except Exception as e:
        print('  解码失败', enc, e)
# 混编码：非 ASCII 段单独用 gbk 还原（AIDA64 的 ini 是 ANSI/GBK）
try:
    txt = raw.decode('gbk')
    print('  -> gbk 全文解码成功')
except UnicodeDecodeError as e:
    print('  -> gbk 全文失败(%s)，改逐行' % e)
    parts = []
    for ln in raw.split(b'\r\n'):
        try:
            parts.append(ln.decode('utf-8'))
        except UnicodeDecodeError:
            try:
                parts.append(ln.decode('gbk'))
            except UnicodeDecodeError:
                parts.append(ln.decode('latin-1'))
    txt = '\r\n'.join(parts)

lines = txt.splitlines()
print('总行数', len(lines))

# 收集 section -> keys
sec = None
sections = {}
for ln in lines:
    s = ln.strip()
    if not s:
        continue
    if s.startswith('[') and s.endswith(']'):
        sec = s
        sections.setdefault(sec, [])
    else:
        if sec is not None:
            sections[sec].append(s)

print('\n=== 所有 section 名 ===')
for k in sections:
    print('  ', k, '(%d 项)' % len(sections[k]))

print('\n=== 含 Log / Sensor / Remote / External 的 section 全文 ===')
for k, v in sections.items():
    if re.search(r'log|sensor|remote|external|lcd|hwmon|osd', k, re.I):
        print('\n[%s]' % k.strip('[]'))
        for item in v:
            print('   ', item)

print('\n=== 全局含 log/interval/csv 的键（不限 section）===')
for k, v in sections.items():
    for item in v:
        if re.search(r'(log|interval|csv|remote)', item, re.I):
            print('  %-40s %s' % (k, item))
