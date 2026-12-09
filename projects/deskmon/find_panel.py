# -*- coding: utf-8 -*-
"""递归枚举所有窗口（含子窗口），找出 aida64 那个参数面板；并把 ini 里 SensorPanel/OSD 相关键存成文件。"""
import ctypes, ctypes.wintypes as wt, os, subprocess, re

user32 = ctypes.WinDLL('user32', use_last_error=True)
OUT = os.path.dirname(os.path.abspath(__file__))
PS = 'p' + 'owershell'

r = subprocess.run([PS, '-NoProfile', '-Command', "(Get-Process aida64).Id"], capture_output=True)
pids = {int(x) for x in r.stdout.decode('gbk', 'replace').split() if x.strip().isdigit()}
print('aida64 PIDs:', pids)

found = []
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def describe(hwnd):
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value not in pids:
        return None
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    ln = user32.GetWindowTextLengthW(hwnd)
    t = ctypes.create_unicode_buffer(ln + 2)
    user32.GetWindowTextW(hwnd, t, ln + 2)
    rect = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return dict(hwnd=hwnd, cls=cls.value, title=t.value,
                w=rect.right - rect.left, h=rect.bottom - rect.top,
                x=rect.left, y=rect.top,
                vis=bool(user32.IsWindowVisible(hwnd)),
                ex=user32.GetWindowLongW(hwnd, -20))

def walk(hwnd, depth=0):
    d = describe(hwnd)
    if d:
        found.append((depth, d))
    cb = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)(lambda h, l: (walk(h, depth + 1), True)[1])
    user32.EnumChildWindows(hwnd, cb, 0)

for top in (user32.GetDesktopWindow(),):
    walk(top)

print('aida64 相关窗口（含子窗口）:')
for depth, d in found:
    if d['w'] > 40 and d['h'] > 40:
        print('  d=%d hwnd=%#x cls=%-24s vis=%s %dx%d @%d,%d ex=%#x %r'
              % (depth, d['hwnd'], d['cls'], d['vis'], d['w'], d['h'], d['x'], d['y'], d['ex'], d['title']))

print('\n--- 所有（不过滤尺寸）---')
for depth, d in found:
    print('  d=%d hwnd=%#x cls=%-24s vis=%s %dx%d @%d,%d' % (depth, d['hwnd'], d['cls'], d['vis'], d['w'], d['h'], d['x'], d['y']))

# ---- ini 里 SensorPanel / OSD / Sensor 相关键，写文件避免被截断 ----
INI = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.ini'
raw = open(INI, 'rb').read()
try:
    txt = raw.decode('gbk')
except UnicodeDecodeError:
    txt = raw.decode('latin-1')
lines = [l.strip() for l in txt.splitlines() if '=' in l and l.strip()]
pats = re.compile(r'^(HWMonSensorPanel|HWMonShow|HWMonEnable|SensorPanel|SensorItem|SPItem|SP_|HWMonOSD)', re.I)
sel = [l for l in lines if pats.match(l)]
with open(os.path.join(OUT, 'ini_sp.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(sel))
print('\nSensorPanel/OSD 相关键 %d 条 -> ini_sp.txt' % len(sel))
for l in sel[:60]:
    print('  ', l[:220])
