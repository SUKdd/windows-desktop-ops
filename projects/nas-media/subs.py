#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""字幕发现与转换：把 SRT / ASS 统一转成浏览器能显示的 WebVTT。"""
import hashlib
import os
import re
import struct

SUB_EXT = ('.srt', '.ass', '.ssa', '.vtt')

# 后缀 -> (标签优先级, 中文名)
LABELS = [
    ('.zh.srt', 0, '中文'),
    ('.en.srt', 1, 'English'),
    ('.srt', 2, '双语'),
    ('.ass', 3, '双语 · 分行'),
    ('_双语版.ass', 4, '双语 · 样式'),
    ('.vtt', 5, '字幕'),
]


def _decode(raw):
    """按 BOM 与候选编码解码，取乱码最少的一种。"""
    if raw.startswith(b'\xff\xfe') or raw.startswith(b'\xfe\xff'):
        try:
            return raw.decode('utf-16')
        except Exception:
            pass
    for enc in ('utf-8-sig', 'gb18030', 'utf-16'):
        try:
            txt = raw.decode(enc)
        except Exception:
            continue
        bad = txt.count('\ufffd') + sum(1 for ch in txt if ch == '\x00')
        if bad == 0:
            return txt
    return raw.decode('utf-8', 'replace')


def discover(video_path):
    """找同名旁挂字幕。返回 [{key,label,path,size}]，按优先级排序。"""
    folder = os.path.dirname(video_path)
    stem = os.path.splitext(os.path.basename(video_path))[0]
    prefix = os.path.join(folder, stem)
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    found = []
    for fn in names:
        if not fn.lower().endswith(SUB_EXT):
            continue
        if not fn.startswith(stem):
            continue
        suffix = fn[len(stem):]
        if suffix not in dict((s, 1) for s, _, _ in LABELS):
            continue
        prio, label = dict((s, (p, l)) for s, p, l in LABELS)[suffix]
        fp = os.path.join(prefix + suffix)
        found.append({'key': hashlib.md5(suffix.encode('utf-8')).hexdigest()[:8],
                      'label': label, 'path': fp, 'prio': prio,
                      'size': os.path.getsize(fp)})
    found.sort(key=lambda x: x['prio'])
    return found


def _ts_srt(s):
    """00:00:04,340 -> 00:00:04.340；也接受点号。"""
    s = s.strip().replace(',', '.')
    m = re.match(r'(?:(\d+):)?(\d{1,2}):(\d{1,2})\.(\d{1,3})$', s)
    if not m:
        return None
    h = int(m.group(1) or 0)
    return '%02d:%02d:%02d.%03d' % (h, int(m.group(2)), int(m.group(3)), int(m.group(4).ljust(3, '0')))


def _ts_ass(s):
    """0:00:04.32 -> 00:00:04.320"""
    s = s.strip()
    m = re.match(r'(\d+):(\d{2}):(\d{2})\.(\d{1,2})$', s)
    if not m:
        return None
    cs = int(m.group(4).ljust(2, '0')) * 10
    return '%02d:%02d:%02d.%03d' % (int(m.group(1)), int(m.group(2)), int(m.group(3)), cs)


def _clean(text):
    text = re.sub(r'\{[^}]*\}', '', text)          # 覆盖标签
    text = text.replace('\\N', '\n').replace('\\n', '\n')
    text = re.sub(r'\\h', ' ', text)
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    text = text.replace('-->', '→')
    text = '\n'.join(l.strip() for l in text.splitlines() if l.strip())
    return text.strip()


def srt_to_vtt(txt):
    txt = txt.replace('\r\n', '\n').replace('\r', '\n').lstrip('\ufeff')
    out = ['WEBVTT', '']
    block = []
    for line in txt.split('\n'):
        if not line.strip():
            if block:
                cue = _emit_srt_block(block)
                if cue:
                    out.append(cue)
                block = []
            continue
        block.append(line)
    if block:
        cue = _emit_srt_block(block)
        if cue:
            out.append(cue)
    return '\n'.join(out) + '\n'


def _emit_srt_block(lines):
    for i, line in enumerate(lines):
        if '-->' in line:
            left, _, right = line.partition('-->')
            a, b = _ts_srt(left), _ts_srt(right)
            if not a or not b:
                return None
            body = _clean('\n'.join(lines[i + 1:]))
            return '%s --> %s\n%s\n' % (a, b, body) if body else None
    return None


def ass_to_vtt(txt):
    txt = txt.replace('\r\n', '\n').lstrip('\ufeff')
    section = ''
    fields = ['Layer', 'Start', 'End', 'Style', 'Name',
              'MarginL', 'MarginR', 'MarginV', 'Effect', 'Text']
    cues = []
    for line in txt.split('\n'):
        s = line.strip()
        if s.startswith('[') and s.endswith(']'):
            section = s[1:-1].lower()
            continue
        if section != 'events':
            continue
        if s.lower().startswith('format:'):
            fields = [x.strip() for x in s.split(':', 1)[1].split(',')]
            continue
        if not s.lower().startswith('dialogue:'):
            continue
        body = s.split(':', 1)[1].lstrip()
        parts = body.split(',', len(fields) - 1)
        if len(parts) < len(fields):
            continue
        rec = dict(zip(fields, parts))
        a, b = _ts_ass(rec.get('Start', '')), _ts_ass(rec.get('End', ''))
        if not a or not b:
            continue
        raw = rec.get('Text', '')
        if re.search(r'\\p\d', raw):        # 矢量绘图，跳过
            continue
        body_txt = _clean(raw)
        if not body_txt:
            continue
        cues.append((a, b, body_txt))
    cues.sort(key=lambda c: c[0])
    out = ['WEBVTT', '']
    for a, b, t in cues:
        out.append('%s --> %s\n%s\n' % (a, b, t))
    return '\n'.join(out) + '\n'


def to_vtt(path):
    raw = open(path, 'rb').read()
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        txt = raw.decode('utf-16')
    else:
        txt = _decode(raw)
    low = path.lower()
    if low.endswith(('.ass', '.ssa')):
        return ass_to_vtt(txt)
    if low.endswith('.vtt'):
        if not txt.lstrip('\ufeff').startswith('WEBVTT'):
            return 'WEBVTT\n\n' + txt
        return txt
    return srt_to_vtt(txt)
