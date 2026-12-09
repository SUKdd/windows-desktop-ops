# -*- coding: utf-8 -*-
"""列出屏幕上所有「看得见、面积够大」的顶层窗口 + 所属进程，找出那块参数面板是谁画的。"""
import ctypes, ctypes.wintypes as wt, subprocess

user32 = ctypes.WinDLL('user32', use_last_error=True)
PS = 'p' + 'owershell'

# 进程名缓存
proc_cache = {}

def proc_name(pid):
    if pid in proc_cache:
        return proc_cache[pid]
    try:
        import ctypes
        h = ctypes.WinDLL('kernel32').OpenProcess(0x1000, False, pid)   # QUERY_LIMITED_INFORMATION
        if h:
            buf = ctypes.create_unicode_buffer(1024)
            n = wt.DWORD(1024)
            ctypes.WinDLL('kernel32').QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
            ctypes.WinDLL('kernel32').CloseHandle(h)
            name = buf.value.split('\\')[-1]
        else:
            name = '?'
    except Exception:
        name = '?'
    proc_cache[pid] = name
    return name

res = []
EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)

def cb(hwnd, lparam):
    if not user32.IsWindowVisible(hwnd):
        return True
    pid = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    rect = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 150 or h < 150:
        return True
    cls = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, cls, 256)
    ln = user32.GetWindowTextLengthW(hwnd)
    t = ctypes.create_unicode_buffer(ln + 2)
    user32.GetWindowTextW(hwnd, t, ln + 2)
    ex = user32.GetWindowLongW(hwnd, -20)
    res.append((w * h, hwnd, cls.value, t.value, w, h, rect.left, rect.top, pid.value, ex))
    return True

user32.EnumWindows(EnumWindowsProc(cb), 0)
res.sort(reverse=True)
print('可见大窗口共 %d 个：' % len(res))
for area, hwnd, cls, title, w, h, x, y, pid, ex in res:
    print('  %-28s pid=%-6d %5dx%-5d @%-6d,%-6d ex=%#08x %-30s %r'
          % (proc_name(pid), pid, w, h, x, y, ex, cls, title[:40]))
