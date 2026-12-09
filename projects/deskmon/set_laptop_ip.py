# -*- coding: utf-8 -*-
"""改笔记本 IP —— 一次性把散落在各处硬编码的笔记本地址全部换掉。

背景：笔记本走 DHCP，换网络/重启后 IP 会变（2026-09-25 从 10.50.73.217
变成 192.168.5.184），而 `SKDD@<ip>` 这个字面量硬编码在 30+ 个脚本里，
手改必漏。这个脚本自动找出所有旧地址并统一替换。

用法：
    python set_laptop_ip.py 192.168.5.184             # 替换（自动备份）
    python set_laptop_ip.py 192.168.5.184 --dry-run   # 只看会改哪些文件
    python set_laptop_ip.py 192.168.5.184 --verify    # 替换后跑一遍连通性自检

覆盖范围：
    1. 本目录（工作区副本）
    2. %LOCALAPPDATA%\\DeskMon（服务运行时副本）

不做的事：
    - 不动 `_keys/known_hosts`（保留旧条目无害，删了反而要重录指纹）
    - 不动 `_backup/`、`__pycache__/`、`*.pyc`（陈旧字节码靠 mtime 自动失效）
    - 不动 `*.png/.bmp/.zip` 等二进制
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOCALAPPDATA = os.environ.get('LOCALAPPDATA', os.path.expanduser('~\\AppData\\Local'))
RUNTIME = os.path.join(LOCALAPPDATA, 'DeskMon')

SCAN_DIRS = [HERE, RUNTIME]

# 注意：**不含 .log**。日志是历史证据，改了会让人事后分不清"当时到底是哪个 IP"。
TEXT_EXT = {'.py', '.bat', '.cmd', '.ps1', '.ps', '.vbs', '.md', '.txt',
            '.json', '.xml', '.ini', '.cfg', '.yaml', '.yml'}

SKIP_DIRS = {'_backup', '__pycache__', '.git', 'outputs', 'assets', 'gadget'}
SKIP_FILES = {'known_hosts', 'known_hosts.old', 'NUL', 'set_laptop_ip.py'}

# 笔记本地址在代码里的固定写法
USER_AT_IP = re.compile(rb'SKDD@(\d{1,3}(?:\.\d{1,3}){3})')


def iter_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name in SKIP_FILES:
                continue
            ext = os.path.splitext(name)[1].lower()
            if ext not in TEXT_EXT:
                continue
            yield os.path.join(dirpath, name)


def find_old_ips():
    """扫描出所有被当作笔记本地址用过的 IP。"""
    hits = {}
    for root in SCAN_DIRS:
        if not os.path.isdir(root):
            continue
        for path in iter_files(root):
            try:
                with open(path, 'rb') as f:
                    data = f.read()
            except OSError:
                continue
            for m in USER_AT_IP.finditer(data):
                hits.setdefault(m.group(1).decode(), set()).add(path)
    return hits


def backup(paths, tag):
    dst_root = os.path.join(HERE, '_backup', 'ip_change_%s' % tag)
    for p in paths:
        for root, prefix in ((HERE, 'workspace'), (RUNTIME, 'runtime')):
            if p.lower().startswith(root.lower()):
                rel = os.path.relpath(p, root)
                dst = os.path.join(dst_root, prefix, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(p, dst)
                break
    return dst_root


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('new_ip', help='笔记本的新 IPv4，例如 192.168.5.184')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--verify', action='store_true', help='替换后跑连通性自检')
    args = ap.parse_args()

    new_ip = args.new_ip.strip()
    if not re.fullmatch(r'\d{1,3}(?:\.\d{1,3}){3}', new_ip):
        print('IP 格式不对: %s' % new_ip)
        return 2

    hits = find_old_ips()
    if not hits:
        print('没找到任何 `SKDD@<ip>` 写法，无需改动。')
        return 0

    old_ips = sorted(hits)
    print('发现旧笔记本地址: %s' % ', '.join(old_ips))
    for ip in old_ips:
        print('  %-16s 出现在 %d 个文件' % (ip, len(hits[ip])))

    if new_ip in old_ips:
        old_ips = [ip for ip in old_ips if ip != new_ip]
        if not old_ips:
            print('已经是 %s 了，无需改动。' % new_ip)
            return 0

    changed = []
    for root in SCAN_DIRS:
        if not os.path.isdir(root):
            print('[跳过] 目录不存在: %s' % root)
            continue
        for path in iter_files(root):
            try:
                with open(path, 'rb') as f:
                    data = f.read()
            except OSError:
                continue
            new_data = data
            for ip in old_ips:
                new_data = new_data.replace(ip.encode(), new_ip.encode())
            if new_data != data:
                changed.append(path)

    if not changed:
        print('没有文件需要修改。')
        return 0

    print('\n待修改 %d 个文件:' % len(changed))
    for p in changed:
        print('  %s' % os.path.relpath(p, os.path.dirname(HERE)))

    if args.dry_run:
        print('\n--dry-run，未写入。')
        return 0

    tag = time.strftime('%Y%m%d_%H%M%S')
    bdir = backup(changed, tag)
    print('\n已备份到: %s' % bdir)

    ok = 0
    for path in changed:
        with open(path, 'rb') as f:
            data = f.read()
        new_data = data
        for ip in old_ips:
            new_data = new_data.replace(ip.encode(), new_ip.encode())
        with open(path, 'wb') as f:
            f.write(new_data)
        ok += 1
    print('已替换 %d 个文件: %s -> %s' % (ok, '/'.join(old_ips), new_ip))

    # 陈旧字节码清掉，免得 python 加载到含旧 IP 的 .pyc
    for root in SCAN_DIRS:
        pc = os.path.join(root, '__pycache__')
        if os.path.isdir(pc):
            shutil.rmtree(pc, ignore_errors=True)
            print('已清理 %s' % pc)

    if args.verify:
        print('\n=== 连通性自检 ===')
        key = os.path.join(HERE, '_keys', 'id_wb')
        kh = os.path.join(HERE, '_keys', 'known_hosts')
        opt = 'UserKnownHostsFile=' + ('"%s"' % kh if ' ' in kh else kh)
        for exe in (r'C:\Program Files\Git\usr\bin\ssh.exe', 'ssh'):
            cmd = [exe, '-i', key, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                   '-o', opt, 'SKDD@' + new_ip, 'hostname']
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
            except (OSError, subprocess.SubprocessError) as e:
                print('  [%s] 失败: %s' % (exe, e))
                continue
            print('  [%s] rc=%s out=%s err=%s' % (
                exe, r.returncode, r.stdout.strip(), r.stderr.strip()[:200]))
            break
    return 0


if __name__ == '__main__':
    sys.exit(main())
