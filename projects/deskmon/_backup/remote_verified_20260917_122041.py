# -*- coding: utf-8 -*-
"""
DeskMon 终端看板
在笔记本的 CMD / 终端窗口里实时显示台式机的温度、功耗、网速。

数据来自台式机的 DeskMon 服务（走 SSH 反向隧道）：
    http://127.0.0.1:8777/data

用法：
    python deskmon_tui.py
    python deskmon_tui.py --url http://127.0.0.1:8777/data
    python deskmon_tui.py --once          # 只画一帧，便于排查
    python deskmon_tui.py --no-color
"""
import argparse
import ctypes
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request

DEFAULT_URL = os.environ.get('DESKMON_URL', 'http://127.0.0.1:8777/data')

# ------------------------------------------------------------------ 终端控制
ANSI_RE = re.compile(r'\033\[[0-9;]*m')


def enable_vt():
    """让 Windows 老版控制台也认 ANSI 转义序列。"""
    if os.name != 'nt':
        return
    _bind()
    try:
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(0xFFFFFFF5)      # STD_OUTPUT_HANDLE = -11
        mode = ctypes.c_uint32()
        if h and k.GetConsoleMode(h, ctypes.byref(mode)):
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            k.SetConsoleMode(h, mode.value | 0x0004)
    except Exception:
        pass


class _COORD(ctypes.Structure):
    _fields_ = [('X', ctypes.c_short), ('Y', ctypes.c_short)]


class _SMALL_RECT(ctypes.Structure):
    _fields_ = [('Left', ctypes.c_short), ('Top', ctypes.c_short),
                ('Right', ctypes.c_short), ('Bottom', ctypes.c_short)]


class _CSBI(ctypes.Structure):
    _fields_ = [('dwSize', _COORD),
                ('dwCursorPosition', _COORD),
                ('wAttributes', ctypes.c_ushort),
                ('srWindow', _SMALL_RECT),
                ('dwMaximumWindowSize', _COORD)]


class _FONT_INFOEX(ctypes.Structure):
    _fields_ = [('cbSize', ctypes.c_ulong),
                ('nFont', ctypes.c_ulong),
                ('dwFontSize', _COORD),
                ('FontFamily', ctypes.c_uint),
                ('FontWeight', ctypes.c_uint),
                ('FaceName', ctypes.c_wchar * 32)]


class _RECT(ctypes.Structure):
    _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long),
                ('right', ctypes.c_long), ('bottom', ctypes.c_long)]


_BOUND = [False]


def _bind():
    """给 Win32 函数声明正确的类型。

    为什么必须做：ctypes 默认把没声明类型的参数/返回值当成 C `int`（32 位），
    而 Windows 的 HANDLE 是 **64 位指针**。一旦句柄值超过 32 位就会被悄悄
    截断，调用直接失败 —— 而且报的还是「参数错误」这种看不出原因的错。
    """
    if _BOUND[0] or os.name != 'nt':
        return
    k = ctypes.windll.kernel32
    u = ctypes.windll.user32
    k.GetStdHandle.restype = ctypes.c_void_p
    k.GetStdHandle.argtypes = [ctypes.c_uint32]
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32,
                              ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32,
                              ctypes.c_void_p]
    k.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    k.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.GetConsoleScreenBufferInfo.argtypes = [ctypes.c_void_p,
                                             ctypes.POINTER(_CSBI)]
    k.GetCurrentConsoleFontEx.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                          ctypes.POINTER(_FONT_INFOEX)]
    k.SetConsoleScreenBufferSize.argtypes = [ctypes.c_void_p, _COORD]
    k.SetConsoleWindowInfo.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                       ctypes.POINTER(_SMALL_RECT)]
    k.GetConsoleWindow.restype = ctypes.c_void_p
    u.MoveWindow.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                             ctypes.c_int, ctypes.c_int, ctypes.c_int]
    u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.AdjustWindowRectEx.argtypes = [ctypes.POINTER(_RECT), ctypes.c_uint32,
                                     ctypes.c_int, ctypes.c_uint32]
    _BOUND[0] = True


def _conout():
    """拿到控制台输出设备的句柄。

    优先用 stdout；**stdout 被重定向时（比如 `python xxx --diag > 文件`）
    GetStdHandle 拿到的不是控制台**，这时直接开 CONOUT$ —— 它指向的还是
    这个进程所在的那个真控制台，量出来的几何信息才准。
    """
    if os.name != 'nt':
        return None
    _bind()
    try:
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(0xFFFFFFF5)          # STD_OUTPUT_HANDLE = -11
        mode = ctypes.c_uint32()
        if h and k.GetConsoleMode(h, ctypes.byref(mode)):
            return h
        h2 = k.CreateFileW('CONOUT$', 0x40000000, 3, None, 3, 0, None)
        if h2 and h2 != ctypes.c_void_p(-1).value:
            if k.GetConsoleMode(h2, ctypes.byref(mode)):
                return h2
    except Exception:
        pass
    return None


def console_window_size():
    """当前控制台**可见窗口**的字符尺寸（列, 行）；不是真控制台就返回 None。

    ⚠ 这里千万别用 os.get_terminal_size() / shutil.get_terminal_size()：
    Windows 上它们给的是**屏幕缓冲区**的尺寸。缓冲区比窗口宽的时候
    （窗口被屏幕大小卡住时就会这样），按缓冲区宽度排版 → 右半边直接
    排到屏幕外面去，底部还会多一条横向滚动条。
    直接问 srWindow 才是「用户真正能看见多少格」。
    """
    h = _conout()
    if h is None:
        return None
    try:
        k = ctypes.windll.kernel32
        info = _CSBI()
        if not k.GetConsoleScreenBufferInfo(h, ctypes.byref(info)):
            return None
        cols = info.srWindow.Right - info.srWindow.Left + 1
        lines = info.srWindow.Bottom - info.srWindow.Top + 1
        if cols < 20 or lines < 5:
            return None
        return cols, lines
    except Exception:
        return None


def fit_console():
    """把控制台窗口撑成「当前字体 + 当前屏幕」正好放得下的尺寸。

    返回撑完之后的 (列, 行)，失败返回 None。

    为什么需要它：原来靠 .bat 里的 `mode con: cols=150 lines=48`，
    小屏上这条命令会失败，控制台就留在默认 80x25，看板被压成一列。
    让程序按「字体格子的像素大小 × 屏幕工作区」自己算，换任何分辨率
    或字体都不用改启动脚本。

    几个关键点：
    - **不能**用 GetLargestConsoleWindowSize：它会给出窗口实际达不到的尺寸，
      然后 SetConsoleWindowInfo 被系统悄悄夹小，缓冲区就比窗口大 →
      右边出现滚动条、内容排到屏幕外面。
    - 边框高度用 AdjustWindowRectEx 问，比拿 SM_CX* 自己加准确。
    - 最后把**缓冲区设成和可见窗口一样大**，滚动条才会消失。
    """
    if os.name != 'nt':
        return None
    try:
        k = ctypes.windll.kernel32
        u = ctypes.windll.user32
        h = _conout()
        if h is None:
            return None                      # 根本没有控制台（管道/服务里）

        # 1) 一个字符占多少像素
        fi = _FONT_INFOEX()
        fi.cbSize = ctypes.sizeof(fi)
        if not k.GetCurrentConsoleFontEx(h, False, ctypes.byref(fi)):
            return None
        cw, ch = fi.dwFontSize.X, fi.dwFontSize.Y
        if cw <= 0 or ch <= 0:
            return None

        # 2) 屏幕工作区（已排除任务栏）
        rc = _RECT()
        if not u.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):
            return None
        wa_w, wa_h = rc.right - rc.left, rc.bottom - rc.top

        # 3) 窗口边框 + 标题栏占掉多少像素
        hwnd = k.GetConsoleWindow()
        fw = fh = 0
        if hwnd:
            style = u.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF     # GWL_STYLE
            exstyle = u.GetWindowLongW(hwnd, -20) & 0xFFFFFFFF   # GWL_EXSTYLE
            r = _RECT(0, 0, 100, 100)
            if u.AdjustWindowRectEx(ctypes.byref(r), style, False, exstyle):
                fw, fh = (r.right - r.left) - 100, (r.bottom - r.top) - 100

        cols = max(20, (wa_w - fw) // cw)
        lines = max(8, (wa_h - fh) // ch)

        # 4) 先缩窗口 → 改缓冲区 → 再放窗口（顺序反了 SetConsoleScreenBufferSize 会失败）
        k.SetConsoleWindowInfo(h, True, ctypes.byref(_SMALL_RECT(0, 0, 0, 0)))
        k.SetConsoleScreenBufferSize(h, _COORD(cols, lines))
        k.SetConsoleWindowInfo(h, True,
                               ctypes.byref(_SMALL_RECT(0, 0, cols - 1, lines - 1)))

        # 5) 像素级贴到工作区左上角，并保证不超出屏幕
        if hwnd:
            u.MoveWindow(hwnd, rc.left, rc.top,
                         cols * cw + fw, lines * ch + fh, True)

        # 6) 以实际拿到的可见尺寸为准；再把缓冲区收成一样大，去掉滚动条
        got = console_window_size()
        if got:
            cols, lines = got
            k.SetConsoleScreenBufferSize(h, _COORD(cols, lines))
        return got or (cols, lines)
    except Exception:
        return None


class C:
    """用最基础的 8/16 色，兼容性最好。"""
    on = True
    R = '\033[0m'
    B = '\033[1m'
    D = '\033[2m'
    GREEN = '\033[92m'
    CYAN = '\033[96m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    WHITE = '\033[97m'
    BG = '\033[40m'

    @classmethod
    def off(cls):
        for k in ('R', 'B', 'D', 'GREEN', 'CYAN', 'YELLOW', 'RED', 'WHITE', 'BG'):
            setattr(cls, k, '')
        cls.on = False


def vlen(s):
    s = ANSI_RE.sub('', s)
    n = 0
    for ch in s:
        n += 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
    return n


def pad(s, w):
    return s + ' ' * max(0, w - vlen(s))


def cut(s, w):
    if vlen(s) <= w:
        return s
    out, n = '', 0
    for ch in ANSI_RE.sub('', s):
        cw = 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
        if n + cw > w:
            break
        out += ch
        n += cw
    return out


def bar(pct, w):
    pct = max(0.0, min(100.0, pct or 0.0))
    n = int(round(pct / 100.0 * w))
    return '#' * n + '.' * (w - n)


SPARK = ' \u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588'


def spark(vals, w):
    if not vals:
        return ''
    vals = vals[-w:]
    mx = max(vals) or 1.0
    return ''.join(SPARK[min(8, int(v / mx * 8))] for v in vals)


# ------------------------------------------------------------------ 数据取值
def color_of(it):
    if not C.on:
        return ''
    n, k = it.get('num'), it.get('kind')
    if n is None:
        return C.D
    if k in ('temp', 'pct'):
        return C.RED if n >= 85 else C.YELLOW if n >= 70 else C.GREEN
    if k == 'power':
        return C.RED if n >= 250 else C.YELLOW if n >= 150 else C.GREEN
    if k == 'fan':
        return C.CYAN
    if k == 'volt':
        return C.CYAN
    return C.GREEN


def pct_of(it):
    n, k = it.get('num'), it.get('kind')
    if n is None:
        return None
    if k in ('temp', 'pct'):
        return n
    if k == 'fan':
        return n / 2500.0 * 100
    if k == 'freq':
        return n / 6000.0 * 100
    if k == 'power':
        return n / 300.0 * 100
    if k == 'volt':
        return n / 1.5 * 100
    return None


def num_of(it):
    n = it.get('num')
    if n is None:
        return str(it.get('value', '--'))
    if float(n).is_integer():
        return str(int(n))
    return ('%.1f' % n) if abs(n) < 100 else ('%.0f' % n)


def val_of(it):
    u = it.get('unit') or ''
    return num_of(it) + (' ' + u if u else '')


def pick(byId, ids):
    for i in ids:
        c = byId.get(i)
        if c and c.get('num') not in (0, None):
            return c
    for i in ids:
        if i in byId:
            return byId[i]
    return None


def fetch(url, timeout=6):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={'Cache-Control': 'no-store'})
    with op.open(req, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8'))


# ------------------------------------------------------------------ 画面拼装
def rule(w, ch='\u2500'):
    return C.D + ch * w + C.R


def section(title, w, note=''):
    left = '\u2500\u2500 ' + C.B + title + C.R + C.D + ' '
    n = max(0, w - vlen(left) - vlen(note) - 2)
    return left + '\u2500' * n + (' ' + note if note else '') + C.R


def metric_row(label, it, barw, valw):
    p = pct_of(it)
    b = bar(p, barw) if p is not None else '\u2591' * barw
    col = color_of(it)
    return ('  ' + C.D + pad(label, 6) + C.R
            + C.D + b + C.R
            + '  ' + col + C.B + val_of(it).rjust(valw) + C.R)


def panel(spec, byId, barw, valw):
    out = [C.B + spec['title'] + C.R]
    for label, ids, _big in spec['rows']:
        it = pick(byId, ids)
        if it:
            out.append(metric_row(label, it, barw, valw))
    return out


def two_col(a, b, width, gap=4, min_lw=27):
    """左右两栏；栏宽不够时自动改成上下堆叠（否则会撑破画布宽度）。"""
    lw = (width - gap) // 2
    if lw < min_lw:
        return a + [''] + b
    out = []
    for i in range(max(len(a), len(b))):
        l = a[i] if i < len(a) else ''
        r = b[i] if i < len(b) else ''
        out.append(pad(l, lw) + ' ' * gap + r)
    return out


def grid_cols(items, width, ncols, valw=10, labelmax=18):
    """把一串条目排成 ncols 列；列宽不够时自动压缩标签和进度条。"""
    if not items:
        return []
    cellw = width // ncols
    labelw = max(6, min(labelmax, cellw - 2 - 8 - 2 - valw))
    barw = min(34, max(6, cellw - 2 - labelw - 2 - valw))
    rows = (len(items) + ncols - 1) // ncols
    out = []
    for r in range(rows):
        line = ''
        for c in range(ncols):
            i = c * rows + r
            if i >= len(items):
                line += ' ' * cellw
                continue
            it = items[i]
            p = pct_of(it)
            b = bar(p, barw) if p is not None else '\u2591' * barw
            cell = ('  ' + C.D + pad(cut(it['label'], labelw), labelw) + C.R
                    + ' ' + C.D + b + C.R
                    + ' ' + color_of(it) + C.B + val_of(it).rjust(valw) + C.R)
            line += pad(cell, cellw)
        out.append(line.rstrip())
    return out


def ncols_for(width):
    if width >= 168:
        return 3
    if width >= 92:
        return 2
    return 1


PANELS = [
    {'title': 'CPU', 'rows': [
        ('TEMP', ['TCPUPKG', 'TCPU'], 1),
        ('PWR', ['PCPUPKG'], 0),
        ('LOAD', ['SCPUUTI'], 0),
        ('CLK', ['SCPUCLK'], 0),
        ('FAN', ['FCPU'], 0),
    ]},
    {'title': 'GPU', 'rows': [
        ('TEMP', ['TGPU1'], 1),
        ('PWR', ['PGPU1'], 0),
        ('LOAD', ['SGPU1UTI'], 0),
        ('CLK', ['SGPU1CLK'], 0),
        ('FAN', ['DGPU1', 'FGPU1'], 0),
    ]},
]

HIST = {'dl': [], 'ul': []}
HIST_N = 70


def render_legacy(j, width, height):
    items = j.get('items') or []
    age = j.get('age', 99)
    ok = bool(items) and age < 8

    def finish(lines):
        """最终保险：一行都不许超宽、一行都不许多。

        超宽 → 控制台会自己折行；超行 → 光标换行把窗口顶上去。
        两者都会让下一帧的 '\\033[H' 对不上位，整屏开始乱。
        """
        if len(lines) > height:
            lines = lines[:height]
        return [ln if vlen(ln) <= width else cut(ln, width) + C.R for ln in lines]

    out = []
    # ---------- 顶栏 ----------
    dot = C.GREEN + '\u25cf' + C.R if ok else C.RED + '\u25cf' + C.R
    left = (C.BG + C.B + ' DESKMON ' + C.R + ' ' + dot + ' '
            + (C.GREEN if ok else C.RED)
            + ('LINK OK' if ok else 'NO DATA') + C.R
            + C.D + '  %d CH   %.1fs' % (len(items), age) + C.R)
    right = C.D + time.strftime('%Y-%m-%d %H:%M:%S') + C.R
    if vlen(left) + vlen(right) > width:
        right = ''                      # 窄屏：先把右上角的时间让出去
    if vlen(left) > width:
        left = cut(left, width) + C.R   # 还是超：截断（cut 会顺带剥掉转义，补个复位）
    out.append(pad(left, max(0, width - vlen(right))) + right)
    out.append(rule(width, '\u2550'))

    if not ok:
        out.append('')
        out.append('  ' + C.RED + C.B + '[!] 没有数据' + C.R)
        out.append('  ' + C.YELLOW + str(j.get('err') or 'AIDA64 可能没在运行。') + C.R)
        out.append('')
        out.append('  ' + C.D + '隧道: 台式机 ssh -R 127.0.0.1:8777 -> 笔记本' + C.R)
        return finish(out)

    byId = {}
    groups = {}
    for it in items:
        byId[it['id']] = it
        groups.setdefault(it['group'], []).append(it)

    bw = 18 if width >= 100 else 12

    # ---------- CPU / GPU ----------
    # 面板进度条宽度按「半栏可用宽度」反推：2(缩进)+6(标签)+2+11(读数) = 21
    lw = (width - 4) // 2
    pbw = max(6, min(18, lw - 21))
    out.append(rule(width))
    left_p = panel(PANELS[0], byId, pbw, 11)
    right_p = panel(PANELS[1], byId, pbw, 11)
    out += two_col(left_p, right_p, width)
    out.append('')

    # ---------- 网络 ----------
    out.append(rule(width))
    best, bestRate, bestTot = 1, -1, -1
    for n in range(1, 9):
        dl, ul = byId.get('SNIC%dDLRATE' % n), byId.get('SNIC%dULRATE' % n)
        if not dl and not ul:
            continue
        rate = ((dl or {}).get('num') or 0) + ((ul or {}).get('num') or 0)
        td, tu = byId.get('SNIC%dTOTDL' % n), byId.get('SNIC%dTOTUL' % n)
        tot = ((td or {}).get('num') or 0) + ((tu or {}).get('num') or 0)
        if rate > bestRate or (rate == bestRate and tot > bestTot):
            best, bestRate, bestTot = n, rate, tot

    dl = byId.get('SNIC%dDLRATE' % best)
    ul = byId.get('SNIC%dULRATE' % best)
    td = byId.get('SNIC%dTOTDL' % best)
    tu = byId.get('SNIC%dTOTUL' % best)
    sp = byId.get('SNIC%dCONNSPD' % best)

    HIST['dl'].append((dl or {}).get('num') or 0)
    HIST['ul'].append((ul or {}).get('num') or 0)
    if len(HIST['dl']) > HIST_N:
        HIST['dl'].pop(0)
        HIST['ul'].pop(0)
    peak = max([100.0] + HIST['dl'] + HIST['ul']) * 1.25

    note = C.D + 'NIC %d' % best + ((' \u00b7 %g Mbps' % sp['num']) if sp and sp.get('num') else '') + C.R
    out.append(section('NET', width, note))
    for lbl, it, col in (('DL', dl, C.GREEN), ('UL', ul, C.CYAN)):
        v = (it or {}).get('num') or 0
        txt = val_of(it) if it else '--'
        out.append('  ' + C.D + pad(lbl, 6) + C.R
                   + C.D + bar(v / peak * 100, bw) + C.R
                   + '  ' + col + C.B + txt.rjust(14) + C.R)
    if td or tu:
        out.append('  ' + C.D + pad('TOT', 6) + C.R
                   + ' ' * bw + '  ' + C.D
                   + ('%s \u2193 / %s \u2191' % (num_of(td) if td else '0',
                                                 num_of(tu) if tu else '0')).rjust(14)
                   + C.R)
    sw = max(20, min(width - 16, 100))
    out.append('  ' + C.D + pad('TREND', 6) + C.R + '  '
               + C.GREEN + spark(HIST['dl'], sw) + C.R)
    out.append('  ' + C.D + pad('', 6) + C.R + '  '
               + C.CYAN + spark(HIST['ul'], sw) + C.R)
    out.append('')

    # ---------- 温度 / 功耗 / 风扇 ----------
    # 先各自攒成整块，再按「剩余高度」从上往下塞：
    # 一块放不下就整块跳过，绝不写超出窗口的行数（超了会滚屏，重画就漂了）。
    pend = []

    temps = [t for t in (groups.get('温度') or []) if t.get('num')]
    if temps:
        tmax = max(t['num'] for t in temps)
        pend.append([rule(width),
                     section('TEMPERATURE', width,
                             C.D + '%d \u00b7 MAX %g \u00b0C' % (len(temps), tmax) + C.R)]
                    + grid_cols(temps, width, ncols_for(width))
                    + [''])

    pwrs = groups.get('功耗') or []
    if pwrs:
        psum = sum(p['num'] for p in pwrs if p.get('num'))
        pend.append([rule(width),
                     section('POWER', width,
                             C.D + '%d \u00b7 TOTAL %g W' % (len(pwrs), psum) + C.R)]
                    + grid_cols(pwrs, width, ncols_for(width))
                    + [''])

    fans = groups.get('风扇') or []
    if fans and height >= 40:
        pend.append([rule(width),
                     section('FAN', width, C.D + str(len(fans)) + C.R)]
                    + grid_cols(fans, width, 2))

    for blk in pend:
        if len(out) + len(blk) <= height:
            out += blk

    return finish(out)


def render_v1(j, width, height):
    """ASCII-only telemetry cockpit: stable cell widths on old Windows consoles."""
    w = max(1, width - 2)
    h = max(1, height - 1)
    items = j.get('items') or []
    ids = {i['id']: i for i in items}
    age = j.get('age', 99) or 0
    live = bool(items) and age < 8 and not j.get('err')
    green, cyan, dim = C.GREEN, C.CYAN, C.D

    def paint(text, color=green):
        return color + text + C.R

    def ascii_text(text):
        return str(text).replace('\u00b0C', 'C').encode('ascii', 'replace').decode('ascii')

    def value(keys):
        it = pick(ids, keys)
        return ascii_text(val_of(it)) if it and live else '--'

    def edge(title, note=''):
        title = ' ' + title + ' '
        note = ' ' + note + ' ' if note else ''
        return paint('+-' + title + '-' * max(0, w - len(title) - len(note) - 4) + note + '-+', cyan)

    def gauge(it, length):
        p = pct_of(it) if it else 0
        n = round(max(0, min(100, p or 0)) * length / 100)
        return paint('[' , dim) + paint('|' * n) + paint('.' * (length-n) + ']', dim)

    def box(title, rows, bw):
        inner = bw - 4
        top = '+-- ' + title + ' ' + '-' * max(0, bw-len(title)-6) + '+'
        # Border and content must occupy exactly the same number of cells.
        inner = bw - 4
        lines = [paint(top, cyan)]
        for row in rows:
            lines.append(paint('| ', dim) + pad(cut(row, inner), inner) + paint(' |', dim))
        lines.append(paint('+' + '-'*(bw-2) + '+', cyan))
        return lines

    out = [paint('  D E S K M O N', cyan) + paint('  /  TELEMETRY CONSOLE', C.WHITE),
           paint('  LOCAL SENSOR UPLINK', dim) + '    ' + paint('LIVE' if live else 'OFFLINE', green if live else C.RED)
           + paint('  /  %03d CHANNELS  /  AGE %.1fs' % (len(items), age), dim), '']
    if not live:
        out += [edge('SIGNAL LOST'), paint('  Waiting for AIDA64 sensor output and the SSH link.', C.YELLOW),
                paint('  Automatic retry enabled. No readings are fabricated.', dim)]
    else:
        bw = (w-3)//2 if w >= 78 else w
        cards = []
        for name, tk, pk, lk, fk in [('01 / CPU', ['TCPUPKG','TCPU'], ['PCPUPKG'], ['SCPUUTI'], ['SCPUCLK']),
                                     ('02 / GPU', ['TGPU1'], ['PGPU1'], ['SGPU1UTI'], ['SGPU1CLK'])]:
            rows = ['', paint('  '+value(tk), C.WHITE) + paint('   /   THERMAL', dim),
                    paint('  '+value(pk), green) + paint('   /   POWER', dim), '',
                    '  LOAD  '+gauge(pick(ids, lk), max(6,bw-28))+' '+paint(value(lk)),
                    '  CLOCK '+paint(value(fk), cyan), '']
            cards.append(box(name, rows, bw))
        if w >= 78:
            out += [pad(a,bw)+'   '+b for a,b in zip(*cards)]
        else:
            out += cards[0] + cards[1]
        cpu_power = ids.get('PCPUPKG', {}).get('num')
        gpu_power = ids.get('PGPU1', {}).get('num')
        combined = ('%.1f W' % (cpu_power + gpu_power)
                    if cpu_power is not None and gpu_power is not None else '--')
        out += ['', paint('  CPU + GPU  '+combined, C.WHITE)
                + paint('   /   COMPONENT SUM ONLY - NOT WALL POWER', dim),
                '', edge('03 / NETWORK', 'REAL-TIME I/O')]
        candidates = [n for n in range(1,9) if 'SNIC%dDLRATE'%n in ids]
        nic = max(candidates, key=lambda n: sum((ids.get('SNIC%d%s'%(n,k),{}).get('num') or 0)
                                              for k in ('DLRATE','ULRATE')), default=1)
        for key, label, color, hist in [('DLRATE','RX / DOWNLOAD',green,'dl'), ('ULRATE','TX / UPLOAD',cyan,'ul')]:
            it = ids.get('SNIC%d%s'%(nic,key))
            vals = HIST[hist]
            vals.append((it or {}).get('num') or 0)
            del vals[:-60]
            levels = ' .:-=+*#%@'
            peak = max(vals) or 1
            trend = ''.join(levels[min(9,int(v/peak*9))] for v in vals[-max(8,w-48):])
            out.append('  '+paint(label.ljust(16),color)+paint(ascii_text(val_of(it)) if it else '--',C.WHITE)
                       +'  '+paint(trend,color))
        out += [paint('  NIC %d  |  60-sample history  |  each trace auto-scaled'%nic,dim), '']
        temps = [i for i in items if i.get('group') == '温度' and i.get('num')]
        out.append(edge('04 / THERMAL MATRIX', '%02d SENSORS'%len(temps)))
        nc = 3 if w >= 120 else 2 if w >= 78 else 1
        cell = w//nc
        remaining = max(0,h-len(out)-4)
        show = temps[:remaining*nc]
        for start in range(0,len(show),nc):
            row = ''
            for it in show[start:start+nc]:
                label = it['id']
                temp = '%g C'%it['num']
                content = '  '+paint(label[:max(5,cell-16)].ljust(max(5,cell-16)),dim)+paint(temp.rjust(8),color_of(it))
                row += pad(content,cell)
            out.append(row)
        if len(show)<len(temps):
            out.append(paint('  + %d sensors not shown at this window size'%(len(temps)-len(show)),dim))
        out += ['', edge('SYSTEM', 'AIDA64 / SSH'),
                paint('  '+ascii_text(j.get('host','DESKTOP'))+'  ::  READ ONLY  ::  CTRL+C EXIT',dim)]
    return [cut(line,w)+C.R for line in out[:h]]


def render_v2(j, width, height):
    """v2：黑客终端风格。ASCII 大字读数 + 严重度渐变条 + 状态灯。

    视觉层次（对比 v1 的"加框表格"）：
    - 顶部 ASCII 大字 DESKMON 标识
    - CPU/GPU 用 **5 行高的大号数字**（3x5 点阵拼出），一眼看到温度/功耗
    - 负载条带渐变字符，越满越"实"
    - 温度矩阵按热度排序，最热的排最前 + 热度条
    - 底部状态栏：实时时钟 + 状态灯
    全部 ASCII 边框（老 conhost 不错位）。
    """
    w = max(1, width - 2)
    h = max(1, height - 1)
    items = j.get('items') or []
    ids = {i['id']: i for i in items}
    age = j.get('age', 99) or 0
    live = bool(items) and age < 8 and not j.get('err')

    def paint(text, color=C.GREEN):
        return color + text + C.R

    def ascii_text(text):
        return str(text).replace('\u00b0C', 'C').encode('ascii', 'replace').decode('ascii')

    def edge(title, note=''):
        title = ' ' + title + ' '
        note = ' ' + note + ' ' if note else ''
        return paint('+-' + title + '-' * max(0, w - len(title) - len(note) - 4) + note + '-+', C.CYAN)

    def box(title, rows, bw):
        inner = bw - 4
        top = '+-- ' + title + ' ' + '-' * max(0, bw - len(title) - 6) + '+'
        lines = [paint(top, C.CYAN)]
        for row in rows:
            lines.append(paint('| ', C.D) + pad(cut(row, inner), inner) + paint(' |', C.D))
        lines.append(paint('+' + '-' * (bw - 2) + '+', C.CYAN))
        return lines

    # ---- 3x5 点阵大数字（列从上到下、行从左到右；# = 亮，空格 = 暗）----
    DIGITS = {
        '0': ['###', '# #', '# #', '# #', '###'],
        '1': ['  #', '  #', '  #', '  #', '  #'],
        '2': ['###', '  #', '###', '#  ', '###'],
        '3': ['###', '  #', '###', '  #', '###'],
        '4': ['# #', '# #', '###', '  #', '  #'],
        '5': ['###', '#  ', '###', '  #', '###'],
        '6': ['###', '#  ', '###', '# #', '###'],
        '7': ['###', '  #', '  #', '  #', '  #'],
        '8': ['###', '# #', '###', '# #', '###'],
        '9': ['###', '# #', '###', '  #', '###'],
        '.': ['   ', '   ', '   ', '   ', ' # '],
        ' ': ['   ', '   ', '   ', '   ', '   '],
        'W': ['   ', '# #', '# #', '###', '   '],
        'C': ['###', '#  ', '#  ', '#  ', '###'],
        '%': ['# #', '  #', ' # ', '#  ', '# #'],
    }

    def big_number(text):
        """把 '53 C' 拼成 5 行大字。返回 5 个字符串（无色，调用者上色）。"""
        glyphs = [DIGITS.get(ch, DIGITS[' ']) for ch in str(text)]
        return [' '.join(g[row] for g in glyphs) for row in range(5)]

    def temp_color(n):
        return C.RED if n >= 85 else C.YELLOW if n >= 70 else C.GREEN

    def heat_bar(n, length=8):
        filled = round(max(0, min(100, n)) * length / 100)
        return paint('#' * filled, temp_color(n)) + paint('.' * (length - filled), C.D)

    out = []
    # ---------- 大字标题 ----------
    logo_lines = big_number('DESKMON') if w >= 70 else None
    if logo_lines:
        # DESKMON 7 字母 x 4 格 = 28 宽，左侧竖排标语
        slogans = ['T E L E M E T R Y',
                   'C O N S O L E',
                   'AIDA64 // SSH LINK',
                   'SESSION %s' % time.strftime('%H:%M')]
        for i, ln in enumerate(logo_lines):
            art = paint(ln.replace('#', '#'), C.CYAN if i % 2 else C.GREEN)
            tag = paint('  ' + slogans[i], C.D) if i < len(slogans) else ''
            out.append('  ' + art + tag)
    else:
        out.append(paint('  DESKMON / TELEMETRY', C.CYAN))
    status = (paint('LINK:UP', C.GREEN) if live else paint('LINK:DOWN', C.RED))
    out.append('  ' + status
               + paint('  CH:%03d  AGE:%.0fs  %s' % (len(items), age,
                                                     time.strftime('%Y-%m-%d')), C.D))
    out.append('')

    if not live:
        out += [edge('SIGNAL LOST'),
                paint('  Awaiting AIDA64 shared memory + reverse tunnel.', C.YELLOW),
                paint('  Auto-retry active. No fake readings are shown.', C.D)]
        return [cut(line, w) + C.R for line in out[:h]]

    # ---------- CPU / GPU 大数字卡片 ----------
    half = (w - 3) // 2 if w >= 78 else w
    cards = []
    for name, tk, pk, lk, fk in [('CPU', ['TCPUPKG', 'TCPU'], ['PCPUPKG'], ['SCPUUTI'], ['SCPUCLK']),
                                 ('GPU', ['TGPU1'], ['PGPU1'], ['SGPU1UTI'], ['SGPU1CLK'])]:
        t_it, p_it = pick(ids, tk), pick(ids, pk)
        rows = ['']
        # 大字温度
        t_big = big_number(ascii_text(val_of(t_it)) if t_it else '--')
        t_col = temp_color(t_it['num']) if t_it and t_it.get('num') else C.GREEN
        # 大字功耗（右半），与温度并排：两块大字各占约一半
        p_big = big_number(ascii_text(val_of(p_it)) if p_it else '--')
        gap = 3
        half_inner = (half - 6 - gap) // 2
        for r in range(5):
            left = pad(cut(t_big[r], half_inner), half_inner)
            right = pad(cut(p_big[r], half_inner), half_inner)
            rows.append('  ' + paint(left, t_col) + ' ' * gap
                        + paint(right, C.WHITE if r < 4 else C.D))
        rows.append('')
        rows.append('  ' + paint('TEMP'.ljust(9), C.D) + paint('POWER'.rjust(half_inner), C.D))
        rows.append('')
        # 负载渐变条
        load = pick(ids, lk)
        p = (pct_of(load) or 0) if load else 0
        bar_len = max(6, half - 24)
        n = round(p * bar_len / 100)
        bars = ''.join(':' if i < n * 0.3 else '=' if i < n * 0.7 else '#' if i < n else '.'
                       for i in range(bar_len))
        rows.append('  ' + paint('LOAD', C.D) + '  ' + paint(bars[:n], C.GREEN)
                    + paint(bars[n:], C.D) + '  ' + paint(val_of(load) if load else '--', C.WHITE))
        rows.append('  ' + paint('CLOCK', C.D) + '  ' + paint(value := (val_of(pick(ids, fk)) if pick(ids, fk) else '--'), C.CYAN))
        cards.append(box(name + ' // ' + ('%s' % ascii_text(val_of(t_it)) if t_it else '--'), rows, half))

    if w >= 78:
        nrows = max(len(c) for c in cards)
        for c in cards:
            while len(c) < nrows:
                c.append('')
        out += [pad(a, half) + ' ' + b for a, b in zip(cards[0], cards[1])]
    else:
        out += cards[0] + [''] + cards[1]

    # ---------- 整机功率口径 ----------
    cpu_power = ids.get('PCPUPKG', {}).get('num')
    gpu_power = ids.get('PGPU1', {}).get('num')
    combined = ('%.1f W' % (cpu_power + gpu_power)
                if cpu_power is not None and gpu_power is not None else '--')
    out += ['',
            '  ' + paint('SYSTEM DRAW', C.D) + '  ' + paint(combined, C.WHITE)
            + paint('  [CPU+GPU ONLY - NOT WALL POWER]', C.D)]

    # ---------- 网络 ----------
    out += ['', edge('NET I/O', '60-SAMPLE HISTORY')]
    cands = [n for n in range(1, 9) if 'SNIC%dDLRATE' % n in ids]
    nic = max(cands, key=lambda n: sum((ids.get('SNIC%d%s' % (n, k), {}).get('num') or 0)
                                       for k in ('DLRATE', 'ULRATE')), default=1)
    for key, label, color, hist in [('DLRATE', 'RX', C.GREEN, 'dl'),
                                    ('ULRATE', 'TX', C.CYAN, 'ul')]:
        it = ids.get('SNIC%d%s' % (nic, key))
        vals = HIST[hist]
        vals.append((it or {}).get('num') or 0)
        del vals[:-60]
        levels = ' .:-=+*#%@'
        peak = max(vals) or 1
        trend = ''.join(levels[min(9, int(v / peak * 9))] for v in vals[-max(8, w - 40):])
        out.append('  ' + paint(label.ljust(4), color)
                   + paint(ascii_text(val_of(it)) if it else '--', C.WHITE).rjust(14)
                   + '  ' + paint(trend, color))

    # ---------- 温度矩阵（按热度排序 + 热度条） ----------
    temps = sorted([i for i in items if i.get('group') == '温度' and i.get('num')],
                   key=lambda i: -i['num'])
    out += ['', edge('THERMAL MATRIX', '%02d SENSORS / HOTTEST FIRST' % len(temps))]
    nc = 2 if w >= 120 else 1 if w >= 78 else 1
    nc = 2 if w >= 120 else 1
    cell = w // max(1, nc)
    label_w = max(8, cell - 22)
    remaining = max(0, h - len(out) - 4)
    show = temps[:remaining * nc]
    for start in range(0, len(show), nc):
        row = ''
        for it in show[start:start + nc]:
            content = ('  ' + paint(cut(it['id'], label_w).ljust(label_w), C.D)
                       + paint(('%g C' % it['num']).rjust(6), temp_color(it['num']))
                       + ' ' + heat_bar(it['num'], 8))
            row += pad(content, cell)
        out.append(row.rstrip())
    if len(show) < len(temps):
        out.append(paint('  + %d more at larger window' % (len(temps) - len(show)), C.D))

    # ---------- 状态栏 ----------
    out += ['', paint('=' * min(w, 60), C.CYAN),
            '  ' + paint(ascii_text(j.get('host', 'DESKTOP')), C.WHITE)
            + paint('  ::  READ-ONLY  ::  CTRL+C EXIT  ::  ', C.D)
            + paint('[OK]', C.GREEN if live else C.RED)]
    return [cut(line, w) + C.R for line in out[:h]]


def sensor_name(it):
    """Human-readable English names; never expose raw codes as labels."""
    sid = it.get('id', '')
    names = {
        'TMOBO': 'Motherboard', 'TCPU': 'Processor sensor',
        'TCPUSOCK': 'Processor socket', 'TCPUPKG': 'Processor package',
        'TCPUIAC': 'Processor cores', 'TPCHDIO': 'Motherboard chipset',
        'TGPU1': 'Graphics processor', 'TGPU1MEM': 'Graphics memory',
        'TGPU1HOT': 'Graphics hotspot', 'FCPU': 'Processor cooling fan',
        'FGPU1': 'Graphics cooling fan 1', 'FGPU1GPU2': 'Graphics cooling fan 2',
    }
    if sid in names:
        return names[sid]
    m = re.fullmatch(r'TCC-(\d+)-(\d+)', sid)
    if m:
        return 'Processor %s / Core %s' % m.groups()
    m = re.fullmatch(r'THDD(\d+)(?:TS(\d+))?', sid)
    if m:
        return 'Storage drive %s / Sensor %s' % (m[1], m[2] or '1')
    label = it.get('label', '')
    if label and label != sid and label.isascii():
        return label
    return 'Unidentified temperature sensor'


def readable_value(it):
    if not it or it.get('num') is None:
        return 'Not available'
    units = {'W': 'watts', 'C': 'Celsius', '\u00b0C': 'Celsius',
             'RPM': 'revolutions/min', 'MHz': 'megahertz',
             'KB/s': 'kilobytes/second', 'MB/s': 'megabytes/second',
             'MB': 'megabytes', 'GB': 'gigabytes', 'V': 'volts'}
    unit = units.get(it.get('unit', ''), it.get('unit', ''))
    return num_of(it) + (' ' + unit if unit else '')


def render(j, width, height):
    """Detailed English cockpit, ASCII borders and explicit measurement scope."""
    w, h = max(1, width - 2), max(1, height - 1)
    items = j.get('items') or []
    ids = {it['id']: it for it in items}
    age = j.get('age')
    live = bool(items) and isinstance(age, (int, float)) and age < 8 and not j.get('err')

    def paint(s, color=C.WHITE):
        return color + s + C.R

    def finish(lines):
        return [cut(line, w) + C.R for line in lines[:h]]

    def edge(title):
        return paint('+-- ' + title + ' ' + '-' * max(0, w - len(title) - 6) + '+', C.CYAN)

    def value(key):
        return readable_value(ids.get(key))

    def box(title, rows, bw):
        title = cut(title, max(0, bw - 6))
        out = [paint('+-- ' + title + ' ' + '-' * max(0, bw - len(title) - 6) + '+', C.CYAN)]
        out += [paint('| ', C.CYAN) + pad(cut(row, max(0, bw - 4)), max(0, bw - 4)) + paint(' |', C.CYAN) for row in rows]
        out.append(paint('+' + '-' * max(0, bw - 2) + '+', C.CYAN))
        return out

    out = [paint(' DESKMON  /  DESKTOP HARDWARE MONITOR', C.CYAN),
           ' ' + paint('Connection: Live' if live else 'Connection: Offline', C.GREEN if live else C.RED)
           + ('  |  Reading age: %.1f seconds' % age if isinstance(age, (float, int)) else '  |  Reading age: unknown')
           + '  |  ' + time.strftime('%Y-%m-%d %H:%M:%S')]
    if not live:
        return finish(out + [edge('SIGNAL LOST'),
            ' Waiting for fresh desktop sensor readings.',
            ' Check the desktop sensor application and network connection.',
            ' Reconnecting automatically. Old readings are not shown as current.'])

    cp, gp = ids.get('PCPUPKG', {}).get('num'), ids.get('PGPU1', {}).get('num')
    combined = '%.1f watts' % (cp + gp) if cp is not None and gp is not None else 'Not available'
    out += [edge('POWER CONSUMPTION'),
            ' ' + paint('Processor + graphics card: ' + combined, C.GREEN),
            ' Whole-computer power: Not measured (requires a wall power meter).',
            ' Component sum excludes other hardware and power-supply losses; overlapping readings are not added.']
    if w < 100 or h < 32:
        for title, tk, pk, lk in [('PROCESSOR', 'TCPUPKG', 'PCPUPKG', 'SCPUUTI'),
                                   ('GRAPHICS CARD', 'TGPU1', 'PGPU1', 'SGPU1UTI')]:
            out += [edge(title), ' Temperature: ' + value(tk), ' Power consumption: ' + value(pk),
                    ' Utilization: ' + value(lk)]
        return finish(out + [' Resize the window to see network, cooling and all temperatures.'])

    bw = (w - 2) // 2
    cards = []
    for title, tk, pk, lk, fk, fan, mem in [
        ('PROCESSOR / Central Processing Unit', 'TCPUPKG', 'PCPUPKG', 'SCPUUTI', 'SCPUCLK', 'FCPU', 'SUSEDMEM'),
        ('GRAPHICS CARD / Graphics Processing Unit', 'TGPU1', 'PGPU1', 'SGPU1UTI', 'SGPU1CLK', 'FGPU1', 'SGPU1USEDDEMEM')]:
        used = ids.get(lk, {}).get('num')
        rows = [paint('Temperature:        ' + value(tk), C.GREEN),
                paint('Power consumption:  ' + value(pk), C.GREEN),
                'Utilization:        ' + value(lk),
                paint('[' + bar(used, max(1, bw - 6)) + ']', C.CYAN) if used is not None else 'Utilization reading is not available',
                'Clock frequency:    ' + value(fk),
                'Cooling fan speed:  ' + value(fan),
                ('System memory used: ' if mem == 'SUSEDMEM' else 'Video memory used:  ') + value(mem)]
        cards.append(box(title, rows, bw))
    out += [pad(a, bw) + '  ' + b for a, b in zip(*cards)]

    candidates = [n for n in range(1, 9) if 'SNIC%dDLRATE' % n in ids]
    nic = max(candidates, key=lambda n: (
        sum(ids.get('SNIC%d%s' % (n, k), {}).get('num') or 0 for k in ('DLRATE', 'ULRATE')),
        sum(ids.get('SNIC%d%s' % (n, k), {}).get('num') or 0 for k in ('TOTDL', 'TOTUL'))), default=1)
    out += [edge('NETWORK TRANSFER / Desktop network adapter %d' % nic)]
    for key, label, color in [('DLRATE', 'Download speed (received)', C.GREEN),
                               ('ULRATE', 'Upload speed (sent)', C.CYAN)]:
        out.append(' ' + paint(pad(label + ':', 29), color) + value('SNIC%d%s' % (nic, key)))
    out.append(' Adapter selected by current traffic; these readings describe the desktop, not the laptop.')

    temps = sorted([it for it in items if it.get('kind') == 'temp' and it.get('num') is not None],
                   key=lambda it: -it['num'])
    out += [edge('COMPONENT TEMPERATURES / Highest readings first'),
            ' All temperatures in degrees Celsius. Sensor numbers follow the monitoring application, not drive letters.',
            ' Color guide: below 70 green / 70-84 yellow / 85+ red. Display bands are not hardware safety limits.']
    nc = 3 if w >= 155 else 2
    cell = w // nc
    available = max(0, h - len(out) - 4)
    show = temps[:available * nc]
    for start in range(0, len(show), nc):
        row = ''
        for it in show[start:start + nc]:
            n = it['num']
            label = sensor_name(it)
            reading = '%g Celsius' % n
            content = ' ' + pad(cut(label, cell - 16), cell - 16) + paint(reading.rjust(13), color_of(it))
            row += pad(content, cell)
        out.append(row)
    if len(show) < len(temps):
        out.append(' %d additional temperatures hidden; enlarge the window to display them.' % (len(temps) - len(show)))
    out += [edge('READING GUIDE'),
            ' Utilization = percentage busy. Clock frequency = operating speed. Fan speed = revolutions per minute.',
            ' Zero is a reported reading; Not available means missing data. Read-only monitor. Press Control+C to exit.']
    return finish(out)


def geom_report():
    """把控制台几何信息整理成一段可读文本（diag 和日志都用它）。"""
    if os.name != 'nt':
        return '非 Windows，跳过'
    k = ctypes.windll.kernel32
    u = ctypes.windll.user32
    out = []

    h = _conout()
    if h is None:
        return ('这个进程没有挂控制台（管道 / 服务里跑的），量不了\n'
                '（stdout 被重定向时也能量：内部会去开 CONOUT$）')

    fi = _FONT_INFOEX()
    fi.cbSize = ctypes.sizeof(fi)
    if k.GetCurrentConsoleFontEx(h, False, ctypes.byref(fi)):
        out.append('字体      : %s %dx%d px'
                   % (fi.FaceName, fi.dwFontSize.X, fi.dwFontSize.Y))
    else:
        out.append('字体      : (拿不到)')

    rc = _RECT()
    if u.SystemParametersInfoW(0x0030, 0, ctypes.byref(rc), 0):
        out.append('工作区    : %dx%d px @ (%d,%d)'
                   % (rc.right - rc.left, rc.bottom - rc.top, rc.left, rc.top))

    info = _CSBI()
    if k.GetConsoleScreenBufferInfo(h, ctypes.byref(info)):
        vc = info.srWindow.Right - info.srWindow.Left + 1
        vl = info.srWindow.Bottom - info.srWindow.Top + 1
        out.append('缓冲区    : %d 列 x %d 行' % (info.dwSize.X, info.dwSize.Y))
        out.append('可见窗口  : %d 列 x %d 行 @ (%d,%d)'
                   % (vc, vl, info.srWindow.Left, info.srWindow.Top))
        if info.dwSize.X != vc:
            out.append('            ^ 缓冲区比窗口宽 → 会多一条横向滚动条')
        if info.dwSize.Y != vl:
            out.append('            ^ 缓冲区比窗口高 → 会多一条纵向滚动条')

    got = console_window_size()
    out.append('本程序将用: ' + ('%d 列 x %d 行' % got if got
                                else '(量不到，退回默认 110x34)'))
    return '\n'.join(out)


def diag():
    """打印控制台几何信息 —— 排查「右边被切掉 / 有滚动条」时先跑这个。"""
    print(geom_report())
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default=DEFAULT_URL)
    ap.add_argument('--interval', type=float, default=1.0)
    ap.add_argument('--once', action='store_true')
    ap.add_argument('--frames', type=int, default=0,
                    help='只画 N 帧就退出（0 = 一直跑），用来验证渲染')
    ap.add_argument('--size', default='',
                    help='强制画布尺寸，如 150x48（不填就跟随真实终端）')
    ap.add_argument('--no-fit', action='store_true',
                    help='不要自动把控制台撑到全屏，用当前窗口尺寸')
    ap.add_argument('--no-color', action='store_true')
    ap.add_argument('--diag', action='store_true',
                    help='只打印控制台几何信息（字体/工作区/可见窗口）然后退出')
    a = ap.parse_args()

    if a.diag:
        return diag()

    forced = None
    if a.size:
        try:
            w, h = a.size.lower().split('x')
            forced = (int(w), int(h))
        except Exception:
            print('--size 格式应为 150x48', file=sys.stderr)
            return 2

    if a.no_color:
        C.off()
    else:
        enable_vt()

    # 自己把控制台撑到屏幕能放下的最大尺寸（--size / --no-fit 时跳过）
    if not forced and not a.no_fit:
        fit_console()

    # 设了 DESKMON_GEOM=<文件> 就把几何信息写进去。
    # 为什么要走环境变量 + 直接写文件：`--diag` 的输出常被 `> 文件` 重定向，
    # 而重定向后 stdout 就不是控制台了；这里在**正式跑的那一次**顺手记一笔，
    # 拿到的一定是真实生效的尺寸。
    geom_path = os.environ.get('DESKMON_GEOM')
    if geom_path:
        try:
            with open(geom_path, 'w', encoding='utf-8') as f:
                f.write('== 撑窗口之前 ==\n')
                f.write(geom_report() + '\n')
                fit_console()
                f.write('\n== 撑窗口之后 ==\n')
                f.write(geom_report() + '\n')
        except Exception:
            pass

    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

    err = None
    if not a.once:
        sys.stdout.write('\033[2J\033[?25l')
        sys.stdout.flush()

    try:
        n = 0
        while True:
            try:
                j = fetch(a.url)
                err = None
            except Exception as e:
                j = {'items': None, 'age': 99, 'err': '连不上台式机看板服务：%s' % e}
                err = e
            if forced:
                cols, rows = forced
            else:
                # 每帧重新问一次可见窗口尺寸：用户手动拖窗口大小也能立刻跟着变
                cols, rows = console_window_size() or (110, 34)
            lines = render(j, cols, rows)
            if a.once:
                print('\n'.join(ANSI_RE.sub('', l) if a.no_color else l for l in lines))
                return 0
            # 最后一帧**不能**再补 '\n'：光标停在最后一行时换行会把窗口顶上去一行，
            # 下一帧 '\033[H' 回到原位就会看到整屏内容往上漂。
            buf = ['\033[H']
            last = len(lines) - 1
            for i, ln in enumerate(lines):
                buf.append(ln + '\033[K')
                if i != last:
                    buf.append('\n')
            buf.append('\033[J')
            sys.stdout.write(''.join(buf))
            sys.stdout.flush()
            n += 1
            if a.frames and n >= a.frames:
                break
            time.sleep(a.interval)
    except KeyboardInterrupt:
        pass
    finally:
        if not a.once:
            sys.stdout.write('\033[?25h\033[0m\n')
            sys.stdout.flush()
    return 0


if __name__ == '__main__':
    sys.exit(main())
