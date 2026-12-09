#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""一键启动：媒体库服务 + 到笔记本的反向隧道（断线自动重连）。

为什么需要隧道：台式机入站 8899 被防火墙拦着，且当前账户不是管理员，加不了放行规则。
隧道由台式机主动连笔记本，因此不受入站限制。跑过一次「开放防火墙.bat」之后，
笔记本可以直接用 http://192.168.31.16:8899/ ，这个脚本就只用来自动拉起服务。
"""
import os
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PY = sys.executable
PORT = 8899
KEY = os.path.join(ROOT, 'win10-tune', '_keys', 'id_wb')
SSH = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH', 'ssh.exe')
ROOTS = [r'E:\YouTube精选_电子信息_20260917', r'E:\梅森公式_YouTube精选']


def port_open():
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex(('127.0.0.1', PORT)) == 0
    finally:
        s.close()


def ensure_server(quiet=False):
    if port_open():
        print('[服务] 已在运行 127.0.0.1:%d' % PORT)
        return None
    args = [PY, os.path.join(HERE, 'media_server.py'), '--port', str(PORT), '--roots'] + ROOTS
    kw = {}
    if quiet:
        kw['creationflags'] = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        kw['stdout'] = open(os.path.join(HERE, 'server.log'), 'ab')
        kw['stderr'] = subprocess.STDOUT
        env = dict(os.environ)
        env['PYTHONIOENCODING'] = 'utf-8'
        kw['env'] = env
    else:
        kw['cwd'] = HERE
        kw['creationflags'] = getattr(subprocess, 'CREATE_NEW_CONSOLE', 0)
    p = subprocess.Popen(args, **kw)
    for _ in range(40):
        time.sleep(0.5)
        if port_open():
            print('[服务] 已启动 127.0.0.1:%d' % PORT)
            return p
    print('[服务] 启动超时，检查 server.log。')
    return p


def tunnel_loop():
    cmd = [SSH, '-i', KEY, '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=no',
           '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=20',
           '-o', 'ServerAliveCountMax=3', '-N', '-R', '%d:127.0.0.1:%d' % (PORT, PORT), 'laptop']
    n = 0
    while True:
        n += 1
        print('[隧道] 第 %d 次连接…' % n, flush=True)
        try:
            rc = subprocess.run(cmd).returncode
        except KeyboardInterrupt:
            print('\n[隧道] 已停止')
            return
        print('[隧道] 断开（rc=%s），3 秒后重试' % rc, flush=True)
        time.sleep(3)


if __name__ == '__main__':
    quiet = '--quiet' in sys.argv
    if quiet:
        sys.stdout = open(os.path.join(HERE, 'tunnel.log'), 'a', buffering=1, encoding='utf-8')
        sys.stderr = subprocess.STDOUT
    print('\n=== %s ===' % time.strftime('%Y-%m-%d %H:%M:%S'))
    print('=' * 52)
    print(' 媒体库  http://127.0.0.1:%d/' % PORT)
    print(' 笔记本  http://127.0.0.1:%d/   （经隧道）' % PORT)
    print(' 局域网  http://192.168.31.16:%d/  （需先放行防火墙）' % PORT)
    print('=' * 52)
    ensure_server(quiet)
    try:
        tunnel_loop()
    except KeyboardInterrupt:
        pass
