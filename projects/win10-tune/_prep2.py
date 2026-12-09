# -*- coding: utf-8 -*-
"""给 .ps1 补 UTF-8 BOM，并同步到老机器（先试共享目录，不行就退回 SCP；先备份，再校验 MD5）。"""
import hashlib, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune'
KEY = os.path.join(HERE, '_keys', 'id_wb')
KH = os.path.join(HERE, '_keys', 'known_hosts')
HOST = 'SKDD@10.50.73.217'
REMOTE_DIR = 'C:/更新改造/win10-tune'


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 20), b''):
            h.update(c)
    return h.hexdigest()


def add_bom(p):
    with open(p, 'rb') as f:
        raw = f.read()
    if raw.startswith(b'\xef\xbb\xbf'):
        return '已有 BOM'
    # 统一换行为 CRLF，PowerShell 更省心
    raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    with open(p, 'wb') as f:
        f.write(b'\xef\xbb\xbf' + raw)
    return '已补 BOM + CRLF'


def push_scp(local, name):
    """SMB 不通时的退路：直接 scp 到老机器的共享目录实体路径。"""
    if not os.path.isfile(KEY):
        return False, '没有私钥 ' + KEY
    remote = '%s:%s/%s' % (HOST, REMOTE_DIR, name)
    args = ['scp', '-i', KEY,
            '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=no',
            '-o', 'UserKnownHostsFile=' + KH,
            '-o', 'ConnectTimeout=15',
            local, remote]
    try:
        p = subprocess.run(args, capture_output=True, timeout=300)
    except Exception as e:
        return False, str(e)
    if p.returncode != 0:
        return False, p.stderr.decode('utf-8', 'replace').strip()
    return True, 'SCP 推送成功'


names = sys.argv[1:]
if not names:
    raise SystemExit('用法: python _prep2.py 文件1.ps1 [文件2.ps1 ...]')

stamp = time.strftime('%m%d_%H%M%S')
ok = True
for n in names:
    src = n if os.path.isabs(n) else os.path.join(HERE, n)
    if not os.path.exists(src):
        print('!! 不存在:', src)
        ok = False
        continue
    print('== %s' % os.path.basename(src))
    print('   %s' % add_bom(src))

    base = os.path.basename(src)
    if os.path.isdir(SHARE):
        dst = os.path.join(SHARE, base)
        if os.path.exists(dst):
            try:
                shutil.copy2(dst, dst + '.bak_' + stamp)
                print('   已备份远端旧文件')
            except Exception as e:
                print('   备份失败（继续）:', e)
        try:
            shutil.copy2(src, dst)
            a, b = md5(src), md5(dst)
            print('   %d B  %s  （走共享目录）' % (os.path.getsize(dst), 'MD5 OK' if a == b else '!! MD5 不一致'))
            if a != b:
                ok = False
        except Exception as e:
            print('   共享复制失败:', e)
            ok = False
    else:
        print('   共享目录不可访问，改走 SCP')
        good, why = push_scp(src, base)
        print('   %s' % why)
        if not good:
            ok = False

sys.exit(0 if ok else 1)
