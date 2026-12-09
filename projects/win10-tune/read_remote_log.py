# -*- coding: utf-8 -*-
"""
读取远端机器（老电脑）写进共享目录的日志 —— 用户不用再复制粘贴任何东西。

默认读:
    \\DESKTOP-HRJVEKE\更新改造\win10-tune\_logs\enable_ssh_latest.log
（每次运行都会被刷新成最新一次）

用法:
    python read_remote_log.py                 读 SSH 脚本的最新日志
    python read_remote_log.py --list          列出 _logs 里所有文件
    python read_remote_log.py --file win10_tune_latest.log
    python read_remote_log.py --tail 40       只看最后 40 行
    python read_remote_log.py --grep WB-RESULT
    python read_remote_log.py --bat           顺便把 bat_*.log 也读出来
"""
import argparse, os, sys, glob

SHARE = r'\\DESKTOP-HRJVEKE\更新改造\win10-tune'
LOGDIR = os.path.join(SHARE, '_logs')


def decode(raw):
    """按 BOM / 常见编码依次尝试。PowerShell 的 Tee-Object 默认写 UTF-16LE。"""
    if raw.startswith(b'\xff\xfe') or raw.startswith(b'\xfe\xff'):
        for enc in ('utf-16', 'utf-16-le'):
            try:
                return raw.decode(enc), enc
            except Exception:
                pass
    for enc in ('utf-8-sig', 'utf-8', 'gbk'):
        try:
            return raw.decode(enc), enc
        except Exception:
            continue
    return raw.decode('gbk', 'replace'), 'gbk(replace)'


def read_file(path):
    try:
        with open(path, 'rb') as f:
            raw = f.read()
    except Exception as e:
        return None, None, str(e)
    text, enc = decode(raw)
    return text, enc, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file', default='enable_ssh_latest.log')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--tail', type=int, default=0)
    ap.add_argument('--grep', default='')
    ap.add_argument('--bat', action='store_true')
    args = ap.parse_args()

    if not os.path.isdir(LOGDIR):
        print('日志目录还不存在: %s' % LOGDIR)
        print('说明远端脚本还没跑过，或者共享没连上。')
        print()
        print('共享根目录内容:')
        try:
            for n in sorted(os.listdir(SHARE)):
                print('   ', n)
        except Exception as e:
            print('    读取失败:', e)
        return 1

    if args.list:
        print('=== %s ===' % LOGDIR)
        for n in sorted(os.listdir(LOGDIR)):
            p = os.path.join(LOGDIR, n)
            try:
                sz = os.path.getsize(p)
                mt = __import__('datetime').datetime.fromtimestamp(os.path.getmtime(p))
                print('   %-46s %8d B   %s' % (n, sz, mt.strftime('%m-%d %H:%M:%S')))
            except Exception as e:
                print('   %-46s <错误 %s>' % (n, e))
        return 0

    targets = [args.file]
    if args.bat:
        targets += ['bat_enable_ssh.log', 'bat_win10_tune.log',
                    'bat_enable_ssh_stderr.log']

    for name in targets:
        path = os.path.join(LOGDIR, name)
        if not os.path.isfile(path):
            print('### %s  —— 不存在' % name)
            continue
        text, enc, err = read_file(path)
        if err:
            print('### %s  —— 读取失败: %s' % (name, err))
            continue
        lines = text.splitlines()
        if args.grep:
            lines = [l for l in lines if args.grep.lower() in l.lower()]
        if args.tail and len(lines) > args.tail:
            lines = lines[-args.tail:]
        print('=' * 70)
        print('### %s   (%s, %d 行)' % (name, enc, len(lines)))
        print('=' * 70)
        for l in lines:
            print(l.rstrip())
        print()

    # 结束标记
    done = os.path.join(LOGDIR, 'enable_ssh.done')
    if os.path.isfile(done) and not args.list:
        t, _, _ = read_file(done)
        print('--- 结束标记 enable_ssh.done ---')
        print(t.strip())
    elev = os.path.join(LOGDIR, 'enable_ssh.elevating')
    if os.path.isfile(elev):
        print()
        print('!! 存在 enable_ssh.elevating：说明脚本停在"等待 UAC 授权"这一步，')
        print('   也就是弹窗没点【是】，或者被取消了。')
    return 0


if __name__ == '__main__':
    sys.exit(main())
