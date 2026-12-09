# -*- coding: utf-8 -*-
"""多轮试验：点击后不同等待时长再键入，看何时能稳定落进输入框。"""
import ctypes, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

with open(bw.CFG_PATH, encoding="utf-8") as f:
    cfg = json.load(f)
px, py = cfg["input_point"]
u32.ShowWindow(cfg["window_hwnd"], 9); u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"]); time.sleep(1.2)

BOX = (px - 460, py - 46, 1300, 92)

def snap():
    return np.asarray(bw.grab_region(*BOX).convert("L")).astype(np.int16)

def chg(a, b):
    d = np.abs(a - b)
    return float(d.mean()), float((d > 30).mean() * 100)

def clear():
    bw.ctrl_key(bw.VK_A); time.sleep(0.12); bw.tap_key(0x2E); time.sleep(0.25)

empty_ref = None
print("轮次  点击后等待  Ctrl+A前框变化  键入后变化(均值/变化比)")
for i, wait in enumerate((0.15, 0.3, 0.5, 0.8, 0.3, 0.8)):
    bw.click_at(px, py); time.sleep(wait)
    after_click = snap()
    clear()
    empty = snap()
    d1 = chg(after_click, empty)
    bw.click_at(px, py); time.sleep(0.1)
    bw.type_unicode("QQQ222")
    time.sleep(0.8)
    d2 = chg(empty, snap())
    print(f"  {i}     {wait:.2f}s      {d1[1]:6.3f}%        {d2[0]:7.3f} / {d2[1]:6.3f}%")

bw.click_at(px, py); time.sleep(0.3); clear()
print("收尾已清空")
