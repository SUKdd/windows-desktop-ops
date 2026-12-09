# -*- coding: utf-8 -*-
"""枚举 aida64.exe 的所有顶层窗口，并用 PrintWindow 抓图存 PNG，验证能不能抓到那个参数面板。"""
import ctypes, ctypes.wintypes as wt, os, sys, subprocess

user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
try:
    ctypes.WinDLL('shcore').SetProcessDpiAwareness(2)   # PER_MONITOR_AWARE
except Exception:
    pass

OUT = os.path.dirname(os.path.abspath(__file__))
PS = 'p' + 'owershell'

# --- 拿 aida64 的 PID ---
r = subprocess.run([PS, '-NoProfile', '-Command', "(Get-Process aida64).Id"],
                   capture_output=True)
pids = [int(x) for x in r.stdout.decode('gbk', 'replace').split() if x.strip().isdigit()]
print('aida64 PIDs:', pids)

EnumWindows = user32.EnumWindows
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

wins = []

def cb(hwnd, lparam):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value in pids:
        cls = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cls, 256)
        ln = user32.GetWindowTextLengthW(hwnd)
        t = ctypes.create_unicode_buffer(ln + 2)
        user32.GetWindowTextW(hwnd, t, ln + 2)
        rect = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        style = user32.GetWindowLongW(hwnd, -16)
        exstyle = user32.GetWindowLongW(hwnd, -20)
        wins.append(dict(hwnd=hwnd, cls=cls.value, title=t.value,
                         w=rect.right - rect.left, h=rect.bottom - rect.top,
                         x=rect.left, y=rect.top, style=style, ex=exstyle,
                         vis=bool(user32.IsWindowVisible(hwnd))))
    return True

EnumWindows(EnumWindowsProc(cb), 0)
print('找到窗口数:', len(wins))
for i, w in enumerate(wins):
    print('  [%d] hwnd=%#x cls=%-28s vis=%s %dx%d @%d,%d ex=%#x title=%r'
          % (i, w['hwnd'], w['cls'], w['vis'], w['w'], w['h'], w['x'], w['y'], w['ex'], w['title']))

# --- PrintWindow 抓图 ---
PW_RENDERFULLCONTENT = 0x00000002

def capture(hwnd, w, h, path):
    hdc = user32.GetWindowDC(hwnd)
    if not hdc:
        return 'GetWindowDC 失败'
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    ok = user32.PrintWindow(hwnd, mdc, PW_RENDERFULLCONTENT)
    if not ok:
        ok = user32.PrintWindow(hwnd, mdc, 0)
    # 保存 PNG：手写 BMP 再交给 GDI+ 太麻烦，直接用 python 写 BMP，再用 PIL 若有
    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                    ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                    ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG),
                    ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD), ('biClrImportant', wt.DWORD)]
    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.biWidth = w
    bi.biHeight = -h          # 负数 = 自顶向下
    bi.biPlanes = 1
    bi.biBitCount = 32
    bi.biCompression = 0      # BI_RGB
    stride = w * 4
    buf = ctypes.create_string_buffer(stride * h)
    got = gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)
    if got == 0:
        return 'GetDIBits 失败'
    # 统计非黑像素，判断是不是抓到了内容
    data = buf.raw
    nonblack = sum(1 for i in range(0, len(data), 4 * 37) if data[i] or data[i + 1] or data[i + 2])
    bmp_path = path + '.bmp'
    with open(bmp_path, 'wb') as f:
        hdr = ctypes.create_string_buffer(14)
        hdr[0:2] = b'BM'
        import struct
        struct.pack_into('<I', hdr, 2, 14 + 40 + len(data))
        struct.pack_into('<I', hdr, 10, 14 + 40)
        f.write(hdr.raw)
        f.write(ctypes.string_at(ctypes.byref(bi), 40))
        f.write(data)
    return 'PrintWindow=%s 采样非黑=%d/%d -> %s' % (ok, nonblack, (len(data) // (4 * 37)) + 1, bmp_path)

for i, w in enumerate(wins):
    if w['w'] < 20 or w['h'] < 20:
        continue
    p = os.path.join(OUT, 'cap_%d' % i)
    msg = capture(w['hwnd'], w['w'], w['h'], p)
    print('  [%d] %s  cls=%s %dx%d' % (i, msg, w['cls'], w['w'], w['h']))
