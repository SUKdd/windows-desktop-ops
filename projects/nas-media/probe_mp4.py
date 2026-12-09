#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""纯 Python 解析 MP4/MOV 容器：时长、分辨率、编码、码率。不依赖 ffprobe。"""
import os
import struct
import sys

CONTAINERS = {b'moov', b'trak', b'mdia', b'minf', b'stbl', b'udta', b'edts'}


def iter_boxes(buf, start, end):
    p = start
    while p + 8 <= end:
        size, typ = struct.unpack('>I4s', buf[p:p + 8])
        hdr = 8
        if size == 1:
            if p + 16 > end:
                return
            size = struct.unpack('>Q', buf[p + 8:p + 16])[0]
            hdr = 16
        elif size == 0:
            size = end - p
        if size < hdr or p + size > end:
            return
        yield typ, p + hdr, p + size
        p += size


def collect(buf, start, end, depth=0, want=None):
    """把整棵树里指定类型的 (payload_start, payload_end) 收集起来。"""
    hits = []
    for typ, s, e in iter_boxes(buf, start, end):
        if want is None or typ == want:
            hits.append((s, e))
        if typ in CONTAINERS and depth < 6:
            hits.extend(collect(buf, s, e, depth + 1, want))
    return hits


def first(buf, start, end, want, depth=0):
    for typ, s, e in iter_boxes(buf, start, end):
        if typ == want:
            return s, e
        if typ in CONTAINERS and depth < 6:
            r = first(buf, s, e, want, depth + 1)
            if r:
                return r
    return None


def scan_moov(buf):
    """moov 在文件尾部时，从尾部缓冲里按签名定位并校验长度。"""
    idx = buf.find(b'moov')
    while idx > 0:
        start = idx - 4
        size = struct.unpack('>I', buf[start:idx])[0]
        if 8 < size <= len(buf) - start and start + size == len(buf) or (8 < size <= len(buf) - start):
            return start + 8, min(start + size, len(buf))
        idx = buf.find(b'moov', idx + 4)
    return None


def probe(fp):
    size = os.path.getsize(fp)
    info = {'size': size, 'dur': 0.0, 'w': 0, 'h': 0, 'vcodec': '', 'acodec': '', 'brand': ''}
    with open(fp, 'rb') as f:
        head = f.read(min(size, 4 * 1024 * 1024))
        is_mp4 = head[4:8] == b'ftyp'
        if not is_mp4:
            info['brand'] = 'not-mp4'
            return info
        info['brand'] = head[8:12].decode('latin-1', 'replace')

        # moov 不在头部时读文件尾部，按签名定位（尾部起点不是盒边界，不能顺序解析）
        buf = head
        moov = first(head, 0, len(head), b'moov')
        if moov is None:
            f.seek(max(0, size - 64 * 1024 * 1024))
            buf = f.read()
            moov = scan_moov(buf)
        if moov is None:
            return info

    ms, me = moov
    mv = first(buf, ms, me, b'mvhd', 1)
    if mv:
        p = mv[0]
        if buf[p] == 1:
            ts, dur = struct.unpack('>IQ', buf[p + 20:p + 32])
        else:
            ts, dur = struct.unpack('>II', buf[p + 12:p + 20])
        info['dur'] = dur / ts if ts else 0.0

    for ts_, te_ in collect(buf, ms, me, 0, b'trak'):
        hd = first(buf, ts_, te_, b'hdlr', 1)
        kind = buf[hd[0] + 8:hd[0] + 12] if hd else b''
        tk = first(buf, ts_, te_, b'tkhd', 1)
        if tk and kind == b'vide':
            p = tk[0]
            off = 88 if buf[p] == 1 else 76
            w, h = struct.unpack('>II', buf[p + off:p + off + 8])
            info['w'], info['h'] = w >> 16, h >> 16
        st = first(buf, ts_, te_, b'stsd', 1)
        if st:
            p = st[0] + 8          # version/flags(4) + entry_count(4)
            if p + 8 <= len(buf):
                codec = buf[p + 4:p + 8].decode('latin-1', 'replace')
                if kind == b'vide' and not info['vcodec']:
                    info['vcodec'] = codec
                elif kind == b'soun' and not info['acodec']:
                    info['acodec'] = codec
    if info['dur']:
        info['br'] = info['size'] * 8 / info['dur'] / 1e6
    else:
        info['br'] = 0.0
    return info


def main():
    roots = sys.argv[1:] or [r'E:\YouTube精选_电子信息_20260917']
    rows = []
    for root in roots:
        for dirpath, _, files in os.walk(root):
            for fn in files:
                if fn.lower().endswith(('.mp4', '.m4v', '.mov')):
                    fp = os.path.join(dirpath, fn)
                    try:
                        rows.append((probe(fp), fp))
                    except Exception as e:  # noqa
                        print('ERR', fn, e)
    print('%-7s %-11s %-7s %-6s %-7s %-6s %s' % ('码率M', '分辨率', '视频', '音频', '时长', '容器', '文件'))
    for i, fp in sorted(rows, key=lambda r: -r[0].get('br', 0)):
        print('%-7.2f %-11s %-7s %-6s %-7s %-6s %s' % (
            i.get('br', 0), '%dx%d' % (i['w'], i['h']) if i['w'] else '-',
            i['vcodec'] or '-', i['acodec'] or '-',
            '%d:%02d' % (i['dur'] // 60, i['dur'] % 60), i['brand'] or '-',
            os.path.basename(fp)))


if __name__ == '__main__':
    main()
