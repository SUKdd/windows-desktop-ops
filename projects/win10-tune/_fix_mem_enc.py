# -*- coding: utf-8 -*-
"""修复 MEMORY.md 的混合编码：逐行按 utf-8 -> gbk 试探解码，统一重写为 UTF-8。
先备份，再修，最后校验。"""
import io
import os
import shutil
import time

MEM = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '.workbuddy-ai', 'memory'))
P = os.path.join(MEM, 'MEMORY.md')

raw = open(P, 'rb').read()
print('原始大小: %d B' % len(raw))

print('\n=== 第 2700~2900 字节 ===')
print(repr(raw[2700:2900]))

print('\n=== 逐行解码诊断（前 25 个失败行）===')
lines = raw.split(b'\n')
print('总行数: %d' % len(lines))
bad = 0
for i, ln in enumerate(lines, 1):
    try:
        ln.decode('utf-8')
    except UnicodeDecodeError:
        bad += 1
        if bad <= 25:
            try:
                alt = ln.decode('gbk')
                print('  行 %-5d utf8 失败 / gbk 成功 : %s' % (i, alt[:70]))
            except Exception:
                print('  行 %-5d 两种都失败           : %r' % (i, ln[:70]))
print('  共 %d 行 utf-8 解码失败' % bad)

# --- 备份 ---
stamp = time.strftime('%Y%m%d_%H%M%S')
bak = P + '.bak_' + stamp
shutil.copy2(P, bak)
print('\n已备份 -> %s' % bak)

# --- 逐行修复 ---
out = []
fixed = 0
for ln in lines:
    try:
        out.append(ln.decode('utf-8'))
        continue
    except UnicodeDecodeError:
        pass
    try:
        s = ln.decode('gbk')
        fixed += 1
        out.append(s)
        continue
    except Exception:
        pass
    s = ln.decode('utf-8', 'replace')
    fixed += 1
    out.append(s)

text = '\n'.join(out)
with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(text)

new = open(P, 'rb').read()
print('修复行数: %d' % fixed)
print('新大小: %d B' % len(new))
try:
    new.decode('utf-8')
    print('校验: 新文件是纯 UTF-8 ✓')
except UnicodeDecodeError as e:
    print('校验: 仍非 UTF-8 ✗ %s' % e)

# 抽样看修复后的首尾
t = new.decode('utf-8')
print('\n=== 修复后开头 300 字 ===')
print(t[:300])
print('\n=== 修复后结尾 300 字 ===')
print(t[-300:])
