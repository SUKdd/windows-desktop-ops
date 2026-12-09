#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""本机媒体库（NAS 雏形）——把视频目录变成可播放的 HTTP 服务。

特点：
  · 支持 HTTP Range，进度条可以随意拖动
  · 页面直接显示编码/码率，标出「直连播放」还是「需转码」
  · 只读，不写任何文件

用法：
  python media_server.py --roots "E:\\YouTube精选_电子信息_20260917" --port 8899
"""
import argparse
import hashlib
import json
import mimetypes
import os
import re
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe_mp4 import probe  # noqa: E402
import subs as submod  # noqa: E402

VIDEO_EXT = ('.mp4', '.m4v', '.mov', '.mkv', '.webm', '.avi', '.ts')
DIRECT_VCODEC = {'avc1', 'av01', 'vp09', 'vp08'}
DIRECT_ACODEC = {'mp4a', 'Opus', 'opus', 'ac-3', 'ec-3'}

STATE = {
    'items': [],
    'by_id': {},
    'roots': [],
    'scan_ts': 0,
    'sent': 0,          # 累计发送字节
    'rate': 0,          # 会话速率 KB/s
    'last': (0, 0.0),
}
LOCK = threading.Lock()
HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, 'index.html')


def human(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return '%.1f %s' % (n, unit) if unit != 'B' else '%d B' % n
        n /= 1024.0


def scan(roots):
    items = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, files in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith('.')]
            for fn in files:
                if not fn.lower().endswith(VIDEO_EXT):
                    continue
                fp = os.path.join(dirpath, fn)
                try:
                    st = os.stat(fp)
                    meta = probe(fp) if fn.lower().endswith(('.mp4', '.m4v', '.mov')) else {
                        'size': st.st_size, 'dur': 0, 'w': 0, 'h': 0,
                        'vcodec': '', 'acodec': '', 'brand': 'other', 'br': 0}
                except Exception:
                    continue
                vid = hashlib.md5(fp.encode('utf-8', 'replace')).hexdigest()[:12]
                group = os.path.basename(os.path.dirname(fp))
                if os.path.normpath(os.path.dirname(fp)) == os.path.normpath(root):
                    group = os.path.basename(root)
                direct = (meta.get('vcodec') in DIRECT_VCODEC and
                          meta.get('acodec') in DIRECT_ACODEC and
                          fn.lower().endswith(('.mp4', '.m4v', '.mov', '.webm')))
                try:
                    tracks = submod.discover(fp)
                except Exception:
                    tracks = []
                items.append({
                    'id': vid, 'name': fn, 'path': fp, 'group': group,
                    'size': st.st_size, 'size_h': human(st.st_size),
                    'dur': round(meta.get('dur', 0), 1),
                    'w': meta.get('w', 0), 'h': meta.get('h', 0),
                    'vcodec': meta.get('vcodec', ''), 'acodec': meta.get('acodec', ''),
                    'br': round(meta.get('br', 0), 2),
                    'direct': bool(direct),
                    'mtime': int(st.st_mtime),
                    'subs': [{k: t[k] for k in ('key', 'label', 'size')} for t in tracks],
                    '_subs': tracks,
                })
    items.sort(key=lambda x: (x['group'], x['name']))
    with LOCK:
        STATE['items'] = items
        STATE['by_id'] = {i['id']: i for i in items}
        STATE['scan_ts'] = time.time()
    return items


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    server_version = 'MediaBay/1.0'

    def log_message(self, fmt, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split('?')[0]
        if path in ('/', '/index.html'):
            try:
                with open(INDEX, 'rb') as f:
                    body = f.read()
            except Exception as e:  # noqa
                return self._json({'error': str(e)}, 500)
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == '/api/list':
            with LOCK:
                items = [{k: v for k, v in i.items() if k not in ('path', '_subs')}
                         for i in STATE['items']]
                total = sum(i['dur'] for i in STATE['items'])
                size = sum(i['size'] for i in STATE['items'])
            return self._json({'items': items, 'total_dur': round(total),
                               'total_size': size, 'roots': STATE['roots']})
        if path == '/api/stat':
            with LOCK:
                sent = STATE['sent']
                rate = STATE['rate']
            return self._json({'sent': sent, 'sent_h': human(sent), 'rate': rate})
        if path.startswith('/api/subs/'):
            vid = path[len('/api/subs/'):]
            with LOCK:
                item = STATE['by_id'].get(vid)
            if not item:
                return self._json({'error': 'missing'}, 404)
            return self._json({'subs': item.get('subs', [])})
        if path.startswith('/subs/'):
            return self._subtitle(path[len('/subs/'):])
        if path.startswith('/stream/'):
            return self._stream(path[len('/stream/'):])
        self._json({'error': 'not found'}, 404)

    def _subtitle(self, rest):
        vid, _, key = rest.partition('/')
        key = key.rsplit('.', 1)[0]          # 去掉 .vtt
        with LOCK:
            item = STATE['by_id'].get(vid)
        if not item:
            return self._json({'error': 'missing'}, 404)
        track = next((t for t in item.get('_subs', []) if t['key'] == key), None)
        if not track:
            return self._json({'error': 'no such subtitle'}, 404)
        ck = (track['path'], track['size'])
        with LOCK:
            hit = STATE.setdefault('vtt_cache', {}).get(ck)
        if hit is None:
            try:
                hit = submod.to_vtt(track['path']).encode('utf-8')
            except Exception as e:  # noqa
                return self._json({'error': str(e)}, 500)
            with LOCK:
                STATE['vtt_cache'][ck] = hit
        self.send_response(200)
        self.send_header('Content-Type', 'text/vtt; charset=utf-8')
        self.send_header('Content-Length', str(len(hit)))
        self.send_header('Cache-Control', 'max-age=60')
        self.end_headers()
        self.wfile.write(hit)

    def _stream(self, vid):
        with LOCK:
            item = STATE['by_id'].get(vid)
        if not item or not os.path.exists(item['path']):
            return self._json({'error': 'missing'}, 404)
        fp = item['path']
        size = os.path.getsize(fp)
        ctype = mimetypes.guess_type(fp)[0] or 'application/octet-stream'
        if fp.lower().endswith('.mkv'):
            ctype = 'video/x-matroska'

        start, end = 0, size - 1
        rng = self.headers.get('Range')
        partial = False
        if rng:
            m = re.match(r'bytes=(\d*)-(\d*)', rng.strip())
            if m:
                if m.group(1):
                    start = int(m.group(1))
                    if m.group(2):
                        end = int(m.group(2))
                elif m.group(2):
                    start = max(0, size - int(m.group(2)))
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header('Content-Range', 'bytes */%d' % size)
                    self.send_header('Content-Length', '0')
                    self.end_headers()
                    return
                end = min(end, size - 1)
                partial = True

        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header('Content-Type', ctype)
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(length))
        if partial:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

        chunk = 256 * 1024
        try:
            with open(fp, 'rb') as f:
                f.seek(start)
                left = length
                while left > 0:
                    data = f.read(min(chunk, left))
                    if not data:
                        break
                    self.wfile.write(data)
                    left -= len(data)
                    self._account(len(data))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return

    def _account(self, n):
        now = time.time()
        with LOCK:
            STATE['sent'] += n
            prev_sent, prev_t = STATE['last']
            if now - prev_t >= 0.5:
                if prev_t:
                    STATE['rate'] = int((STATE['sent'] - prev_sent) / (now - prev_t) / 1024)
                STATE['last'] = (STATE['sent'], now)


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('223.5.5.5', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--roots', nargs='+', default=[r'E:\YouTube精选_电子信息_20260917'])
    ap.add_argument('--port', type=int, default=8899)
    ap.add_argument('--bind', default='0.0.0.0')
    args = ap.parse_args()

    STATE['roots'] = args.roots
    t0 = time.time()
    items = scan(args.roots)
    print('扫描 %d 个视频，%.1fs' % (len(items), time.time() - t0))
    print('本机:  http://127.0.0.1:%d/' % args.port)
    print('局域网: http://%s:%d/' % (lan_ip(), args.port))
    sys.stdout.flush()

    srv = ThreadingHTTPServer((args.bind, args.port), Handler)
    srv.daemon_threads = True
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
