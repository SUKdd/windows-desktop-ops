#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""双机协同控制台 —— 把台式机与笔记本的画面、负载、命令汇到同一页面。

用法:  python duo_hub.py [--port 8765]
依赖:  本机 anaconda python（Pillow）、对笔记本的 SSH 免密通道
"""
import argparse
import atexit
import base64
import io
import json
import os
import subprocess
import sys
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AGENT = os.path.join(HERE, 'agent.py')
INDEX = os.path.join(HERE, 'index.html')
KEY = os.path.join(ROOT, 'win10-tune', '_keys', 'id_wb')
LAPTOP = 'laptop'
REMOTE_PY = r'C:\Users\Administrator\Tools\py313\python.exe'
REMOTE_AGENT = 'C:/Users/Administrator/Downloads/duo_agent.py'
PS = 'powershell'
PSFLAGS = ['-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass']

WIDTH = 960
INTERVAL = 0.38
JPEG_Q = 62
NO_WIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def enc_ps(text):
    return base64.b64encode(text.encode('utf-16-le')).decode('ascii')


def ssh_base():
    return ['ssh', '-i', KEY, '-o', 'BatchMode=yes',
            '-o', 'StrictHostKeyChecking=no', '-o', 'ServerAliveInterval=15',
            '-o', 'ConnectTimeout=8', LAPTOP]


class Agent(object):
    """一条长驻采集通道：子进程持续吐 F/S/E 行。"""

    def __init__(self, name, kind):
        self.name = name
        self.kind = kind
        self.proc = None
        self.frame = None          # 已编码的 JPEG
        self.raw = None            # 差分基准
        self.size = (0, 0)
        self.frame_seq = 0
        self.frame_ts = 0.0
        self.stats = {}
        self.stats_ts = 0.0
        self.last_err = ''
        self.restarts = 0
        self.cond = threading.Condition()
        self._stop = False
        threading.Thread(target=self._run, daemon=True).start()

    def _cmd(self):
        if self.kind == 'local':
            return [sys.executable, AGENT, '--width', str(WIDTH), '--interval', str(INTERVAL)]
        inner = '"%s" "%s" --width %d --interval %s' % (REMOTE_PY, REMOTE_AGENT, WIDTH, INTERVAL)
        return ssh_base() + [inner]

    def _run(self):
        while not self._stop:
            try:
                self.proc = subprocess.Popen(self._cmd(), stdout=subprocess.PIPE,
                                             stderr=subprocess.DEVNULL, bufsize=1 << 16,
                                             creationflags=NO_WIN)
            except Exception as e:  # noqa
                self.last_err = 'spawn %s' % e
                time.sleep(3)
                continue
            self._read_loop()
            if self._stop:
                break
            self.restarts += 1
            time.sleep(2)

    def _read_loop(self):
        f = self.proc.stdout
        while not self._stop:
            line = f.readline()
            if not line:
                break
            s = line.decode('utf-8', 'replace').strip()
            if len(s) < 3:
                continue
            head = s[:2]
            if head == 'F ':
                try:
                    _, dims, mode, b64 = s.split(' ', 3)
                    w, h = [int(x) for x in dims.split('x')]
                    payload = zlib.decompress(base64.b64decode(b64))
                except Exception as e:  # noqa
                    self.last_err = 'frame %s' % e
                    continue
                nbytes = w * h * 3
                if mode == 'k' or self.raw is None or len(self.raw) != nbytes:
                    raw = payload
                else:
                    a = int.from_bytes(payload, 'little')
                    b = int.from_bytes(self.raw, 'little')
                    raw = (a ^ b).to_bytes(nbytes, 'little')
                self.raw = raw
                try:
                    img = Image.frombytes('RGB', (w, h), raw, 'raw', 'BGR', w * 3, 1)
                    buf = io.BytesIO()
                    img.save(buf, 'JPEG', quality=JPEG_Q)
                    jpg = buf.getvalue()
                except Exception as e:  # noqa
                    self.last_err = 'encode %s' % e
                    continue
                with self.cond:
                    self.frame = jpg
                    self.size = (w, h)
                    self.frame_seq += 1
                    self.frame_ts = time.time()
                    self.cond.notify_all()
            elif head == 'S ':
                try:
                    st = json.loads(s[2:])
                except Exception:
                    continue
                self.stats = st
                self.stats_ts = time.time()
            elif head == 'E ':
                self.last_err = s[2:]

    def stop(self):
        self._stop = True
        if self.proc:
            try:
                self.proc.kill()
            except Exception:
                pass

    def snapshot(self):
        st = dict(self.stats)
        st['online'] = bool(self.stats_ts) and (time.time() - self.stats_ts) < 9
        st['name'] = self.name
        st['age'] = round(time.time() - self.frame_ts, 2) if self.frame_ts else None
        st['err'] = self.last_err
        st['restarts'] = self.restarts
        st['dim'] = '%dx%d' % self.size
        return st

    def wait_frame(self, last_seq, timeout=6.0):
        with self.cond:
            if self.frame_seq == last_seq:
                self.cond.wait(timeout)
            return self.frame_seq, self.frame


def run_ps(target, text, timeout=30):
    wrapped = '[Console]::OutputEncoding=[Text.Encoding]::UTF8;' + text
    if target == 'local':
        cmd = [PS] + PSFLAGS + ['-EncodedCommand', enc_ps(wrapped)]
    else:
        cmd = ssh_base() + [PS + ' ' + ' '.join(PSFLAGS) + ' -EncodedCommand ' + enc_ps(wrapped)]
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WIN)
        out = p.stdout.decode('utf-8', 'replace')
        err = p.stderr.decode('utf-8', 'replace')
        err = '\n'.join(l for l in err.splitlines() if not l.startswith('#< CLIXML'))
        return (out + ('\n' + err if err.strip() else '')).strip() or '(无输出)'
    except subprocess.TimeoutExpired:
        return '(超时 %ds)' % timeout
    except Exception as e:  # noqa
        return '(失败: %s)' % e


class Hub(object):
    def __init__(self):
        self.local = Agent('DESKTOP', 'local')
        self.remote = Agent('LAPTOP', 'remote')
        self.t0 = time.time()

    def stats(self):
        return {'local': self.local.snapshot(), 'remote': self.remote.snapshot(),
                'uptime': round(time.time() - self.t0)}


HUB = None


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'DuoHub/1.0'

    def log_message(self, fmt, *a):
        pass

    def _send(self, code, body, ctype='application/json; charset=utf-8'):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path in ('/', '/index.html'):
            try:
                with open(INDEX, 'rb') as f:
                    return self._send(200, f.read(), 'text/html; charset=utf-8')
            except Exception as e:  # noqa
                return self._send(500, 'index.html 缺失: %s' % e, 'text/plain; charset=utf-8')
        if path == '/api/stats':
            return self._send(200, json.dumps(HUB.stats(), ensure_ascii=False))
        if path.startswith('/stream/'):
            who = path.rsplit('/', 1)[-1]
            agent = {'desktop': HUB.local, 'laptop': HUB.remote}.get(who)
            if not agent:
                return self._send(404, '{}')
            return self._stream(agent)
        return self._send(404, '{}')

    def _stream(self, agent):
        self.send_response(200)
        self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=frame')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        seq = 0
        try:
            while True:
                seq, data = agent.wait_frame(seq, timeout=8.0)
                if not data:
                    continue
                self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: '
                                 + str(len(data)).encode() + b'\r\n\r\n' + data + b'\r\n')
                self.wfile.flush()
        except Exception:
            return

    def do_POST(self):
        n = int(self.headers.get('Content-Length') or 0)
        raw = self.rfile.read(n) if n else b'{}'
        try:
            req = json.loads(raw.decode('utf-8'))
        except Exception:
            req = {}
        if self.path.split('?')[0] == '/api/cmd':
            target = req.get('target', 'remote')
            text = (req.get('text') or '').strip()
            out = run_ps('local' if target == 'local' else 'remote', text) if text else '(空命令)'
            return self._send(200, json.dumps({'out': out}, ensure_ascii=False))
        return self._send(404, '{}')


def main():
    global HUB
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8765)
    args = ap.parse_args()

    HUB = Hub()
    atexit.register(lambda: (HUB.local.stop(), HUB.remote.stop()))

    srv = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    srv.daemon_threads = True
    print('双机控制台: http://127.0.0.1:%d' % args.port)
    sys.stdout.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        HUB.local.stop()
        HUB.remote.stop()


if __name__ == '__main__':
    main()
