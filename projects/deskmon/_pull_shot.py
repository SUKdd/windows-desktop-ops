# -*- coding: utf-8 -*-
"""测试把笔记本上的截图拉回来的两种姿势：scp（正斜杠）/ base64 兜底。"""
import base64
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
R_SHOT = 'C:/Users/SKDD/_deskmon_show.png'
L_SHOT = os.path.join(HERE, '_laptop_shot.png')

SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']


def run(args, timeout=180, binary=False):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    if binary:
        return r.stdout, r.stderr, r.returncode
    return (r.stdout.decode('gbk', 'replace').strip(),
            r.stderr.decode('gbk', 'replace').strip(), r.returncode)


print('--- 远端文件在不在 ---')
o, e, rc = run(['ssh'] + SSH_OPTS + [HOST, 'cmd /c dir "C:\\Users\\SKDD\\_deskmon_show.png"'])
print(rc, o[-300:] or e[:200])

print('\n--- 姿势 A：scp（本地目标用正斜杠）---')
if os.path.exists(L_SHOT):
    os.remove(L_SHOT)
o, e, rc = run(['scp'] + SSH_OPTS + ['%s:%s' % (HOST, R_SHOT), L_SHOT.replace('\\', '/')])
print('rc =', rc, e[:300])
print('本地文件 =', os.path.exists(L_SHOT),
      os.path.getsize(L_SHOT) if os.path.exists(L_SHOT) else '')

if not os.path.exists(L_SHOT):
    print('\n--- 姿势 B：base64 兜底 ---')
    ps = ("[Convert]::ToBase64String([IO.File]::ReadAllBytes('C:\\Users\\SKDD\\_deskmon_show.png'))")
    o, e, rc = run(['ssh', '-T'] + SSH_OPTS + [HOST,
                   'powershell -NoProfile -Command "%s"' % ps], binary=True)
    txt = o.decode('ascii', 'ignore').strip()
    print('rc =', rc, 'base64 长度 =', len(txt))
    if txt:
        with open(L_SHOT, 'wb') as f:
            f.write(base64.b64decode(txt))
        print('本地文件 =', os.path.exists(L_SHOT), os.path.getsize(L_SHOT))
