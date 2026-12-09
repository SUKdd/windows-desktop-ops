# -*- coding: utf-8 -*-
import os, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune'
docs = ['老机器启动慢_根因定位报告.md', '老机器体检与优化报告.md', '交接说明_给其他Agent.md']
def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(65536), b''):
            h.update(b)
    return h.hexdigest()
for d in docs:
    s = os.path.join(HERE, d)
    t = os.path.join(SHARE, d)
    if not os.path.isfile(s):
        print('本地缺失: ' + d); continue
    ls = os.path.getsize(s)
    try:
        shutil.copy2(s, t)
        ok = os.path.isfile(t) and md5(s) == md5(t)
        print('%-34s %7d B  ->  共享 %s' % (d, ls, 'OK' if ok else 'FAIL'))
    except Exception as e:
        print('%-34s 复制失败: %s' % (d, e))
