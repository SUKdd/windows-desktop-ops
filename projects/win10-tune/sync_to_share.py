# -*- coding: utf-8 -*-
"""把本地改好的脚本同步到老机器的共享目录（先备份，再复制，最后校验 MD5）。

用法: python sync_to_share.py
"""
import hashlib, io, os, shutil, time

LOCAL = os.path.dirname(os.path.abspath(__file__))
SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune'

FILES = [
    'enable_ssh.ps1',
    'Run_EnableSSH.bat',
    'Run_Win10_Tune.bat',
    'Run_FixShare.bat',
    'make_bats.py',
    'read_remote_log.py',
    '远程操作_SSH方案.md',
    # 卸载 / 扫尾用的脚本（只在需要时同步，不会自动跑）
    'uninstall_wxdc2.ps1',
    '_wxdc_state.ps1',
    '_wxdc_sweep.ps1',
    '_wxdc_leftover.ps1',
    # 交接文档（给别的 Agent 接手用）
    '交接说明_给其他Agent.md',
    # 桌面直播台（让用户实时看见 Agent 在干什么）
    'Live_Mirror.ps1',
    'Run_直播窗口.bat',
    '_live_open.ps1',
    '_live_helper.ps1',
]

stamp = time.strftime('%m%d_%H%M%S')


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


if not os.path.isdir(SHARE):
    raise SystemExit('共享目录不可访问: %s' % SHARE)

for name in FILES:
    src = os.path.join(LOCAL, name)
    dst = os.path.join(SHARE, name)
    if not os.path.exists(src):
        print('  跳过（本地没有）:', name)
        continue

    # 先备份远端已有文件，绝不直接覆盖
    if os.path.exists(dst):
        bak = dst + '.bak_' + stamp
        try:
            shutil.copy2(dst, bak)
            print('  已备份:', os.path.basename(bak))
        except Exception as e:
            print('  备份失败（继续）:', name, e)

    try:
        shutil.copy2(src, dst)
    except Exception as e:
        print('  复制失败:', name, e)
        continue

    a, b = md5(src), md5(dst)
    print('  %-24s %8d B  %s' % (name, os.path.getsize(dst),
                                 'MD5 OK' if a == b else '!! MD5 不一致'))

print()
print('远端目录现状:')
for n in sorted(os.listdir(SHARE)):
    p = os.path.join(SHARE, n)
    kind = '<DIR>' if os.path.isdir(p) else '%d B' % os.path.getsize(p)
    print('   %-52s %s' % (n, kind))

logdir = os.path.join(SHARE, '_logs')
print()
if os.path.isdir(logdir):
    print('远端日志目录 _logs:')
    for n in sorted(os.listdir(logdir)):
        p = os.path.join(logdir, n)
        print('   %-46s %d B' % (n, os.path.getsize(p)))
else:
    print('远端还没有 _logs 目录（脚本跑完会自动建）')
