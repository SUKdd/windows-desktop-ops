# -*- coding: utf-8 -*-
"""查点击坐标属于哪个 HWND/进程，并看点击是否让输入框出现焦点态。"""
import ctypes, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw
from ctypes import wintypes

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.WindowFromPoint.argtypes = [wintypes.POINT]
u32.WindowFromPoint.restype = ctypes.c_void_p
u32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
u32.GetAncestor.restype = ctypes.c_void_p
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]
u32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]

def title(h):
    n = u32.GetWindowTextLengthW(h or 0)
    b = ctypes.create_unicode_buffer(n + 1)
    u32.GetWindowTextW(h or 0, b, n + 1)
    return b.value

def cls(h):
    b = ctypes.create_unicode_buffer(256)
    u32.GetClassNameW(h or 0, b, 256)
    return b.value

cfg = json.load(open(bw.CFG_PATH, encoding="utf-8"))
px, py = cfg["input_point"]
u32.ShowWindow(cfg["window_hwnd"], 9); u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"]); time.sleep(1.2)

pt = wintypes.POINT(px, py)
h = u32.WindowFromPoint(pt)
print(f"点击点 ({px},{py}) 归属 HWND={h}  class={cls(h)!r}  title={title(h)!r}  pid={bw.window_pid(h)}")
print(f"目标窗口 HWND={cfg['window_hwnd']}  pid={bw.window_pid(int(cfg['window_hwnd']))}")
print(f"祖先(GA_ROOT) = {u32.GetAncestor(h, 2)}   是否就是目标 = {u32.GetAncestor(h, 2) == int(cfg['window_hwnd'])}")
print(f"本脚本 pid = {os.getpid()}")

BOX = (px - 460, py - 55, 1400, 110)
def snap():
    return np.asarray(bw.grab_region(*BOX).convert("L")).astype(np.int16)
def chg(a, b):
    d = np.abs(a - b); return round(float(d.mean()), 3), round(float((d > 30).mean() * 100), 3)

a = snap()
bw.click_at(px, py)
time.sleep(0.7)
b = snap()
print("点击前后输入框区域像素差 =", chg(a, b), "（>0 说明出现了焦点态）")
bw.grab_region(*BOX).save("logs/_focus_after.png")
