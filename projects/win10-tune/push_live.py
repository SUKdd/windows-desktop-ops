# -*- coding: utf-8 -*-
"""把直播台相关文件推到老机器共享目录（先备份，再复制，最后校验 MD5）。"""
import hashlib, os, shutil, time

HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune'

FILES = [
    'Live_Mirror.ps1',
    'Run_直播窗口.bat',
    '_live_open.ps1',
    '_live_helper.ps1',
    '_storage.ps1',
    'ssh_remote.py',
    'make_live_bat.py',
]

if not os.path.isdir(SHARE):
    raise SystemExit('共享目录不可访问: %s' % SHARE)

stamp = time.strftime('%m%d_%H%M%S')


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


for name in FILES:
    src = os.path.join(HERE, name)
    dst = os.path.join(SHARE, name)
    if not os.path.exists(src):
        print('  跳过（本地没有）:', name)
        continue
    if os.path.exists(dst):
        try:
            shutil.copy2(dst, dst + '.bak_' + stamp)
        except Exception as e:
            print('  备份失败（继续）:', name, e)
    try:
        shutil.copy2(src, dst)
    except Exception as e:
        print('  复制失败:', name, e)
        continue
    a, b = md5(src), md5(dst)
    print('  %-24s %7d B  %s' % (name, os.path.getsize(dst),
                                 'MD5 OK' if a == b else '!! MD5 不一致'))

# 顺手建好直播台的目录
live = os.path.join(SHARE, '_live')
for sub in ('', 'inbox', 'out', 'run'):
    d = os.path.join(live, sub)
    if not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
        print('  已建目录:', d)
print('  直播台目录就绪:', live)
