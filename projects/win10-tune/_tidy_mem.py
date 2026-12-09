# -*- coding: utf-8 -*-
"""MEMORY.md 收尾清理：
  1) 修掉第 36 行的乱码残留片段（开头被截断留下的）
  2) 删掉与文件末尾重复的那一节（保留末尾那份更完整的）
  3) 备份 + 校验
"""
import io
import os
import shutil
import time

MEM = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), '..', '.workbuddy-ai', 'memory'))
P = os.path.join(MEM, 'MEMORY.md')

text = io.open(P, encoding='utf-8').read()
lines = text.split('\n')
print('原始: %d 行 / %d 字符' % (len(lines), len(text)))

# ---- 1) 修乱码残留 ----
bad_idx = None
for i, ln in enumerate(lines):
    if '\ufffd' in ln or '��' in ln:
        bad_idx = i
        break
if bad_idx is not None:
    print('发现乱码行 %d: %r' % (bad_idx + 1, lines[bad_idx]))
    lines[bad_idx] = '**\u26a0\ufe0f 含公式图的 PPT 不能只看 PDF 文字层就算验收。**'
    print('  已替换为: %r' % lines[bad_idx])
else:
    print('没有发现乱码行')

# ---- 2) 删除头部重复的"老机器"一节 ----
HEAD_MARK = '## 老机器（DESKTOP-HRJVEKE）开机 171 秒'
head_start = None
for i, ln in enumerate(lines):
    if ln.startswith(HEAD_MARK):
        head_start = i
        break

if head_start is not None:
    # 这一节到下一个 '## ' 为止
    end = len(lines)
    for j in range(head_start + 1, len(lines)):
        if lines[j].startswith('## '):
            end = j
            break
    print('头部重复节: 行 %d ~ %d（%d 行）' % (head_start + 1, end, end - head_start))
    del lines[head_start:end]
    # 清掉前面多出来的空行/分隔线
    while head_start < len(lines) and lines[head_start].strip() in ('', '---'):
        del lines[head_start]
    print('  已删除')
else:
    print('头部没有找到该节')

text2 = '\n'.join(lines)
print('清理后: %d 行 / %d 字符' % (len(lines), len(text2)))

stamp = time.strftime('%Y%m%d_%H%M%S')
bak = P + '.bak2_' + stamp
shutil.copy2(P, bak)
print('已备份 -> %s' % bak)

with io.open(P, 'w', encoding='utf-8', newline='') as f:
    f.write(text2)

new = open(P, 'rb').read()
new.decode('utf-8')
print('新大小: %d B  纯 UTF-8 ✓' % len(new))

print('\n=== 清理后所有标题 ===')
for i, ln in enumerate(new.decode('utf-8').split('\n'), 1):
    if ln.startswith('## ') or ln.startswith('# '):
        print('  %4d  %s' % (i, ln))
