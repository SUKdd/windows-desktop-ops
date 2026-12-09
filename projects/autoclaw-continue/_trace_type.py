# -*- coding: utf-8 -*-
"""确认键入（含中文）能进输入框，量化像素差判据，并读出实际内容。"""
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
u32.SetForegroundWindow(cfg["window_hwnd"]); time.sleep(1.0)

ocr = bw.Ocr(lambda m: None); ocr.load("rapidocr")
BOX = (px - 460, py - 46, 1300, 92)

def snap():
    return np.asarray(bw.grab_region(*BOX).convert("L")).astype(np.int16)

def metrics(a, b):
    d = np.abs(a - b)
    return float(d.mean()), float((d > 30).mean() * 100)

def read_box(tag):
    bw.grab_region(*BOX).save(f"logs/_type_{tag}.png")
    return ocr.run(bw.grab_region(*BOX))

def reset():
    bw.click_at(px, py); time.sleep(0.3)
    for _ in range(2):
        bw.ctrl_key(bw.VK_A); time.sleep(0.1); bw.tap_key(0x2E); time.sleep(0.2)

reset()
base = snap()
print(f"空框噪声：均值差/变化比 = {metrics(base, snap())}")

for label, text in (("ASCII", "QQQ222"), ("中文继续", "继续"), ("中文两遍继续继续", "继续继续")):
    reset()
    empty = snap()
    t0 = time.time()
    bw.type_unicode(text)
    dt = time.time() - t0
    time.sleep(0.7)
    m = metrics(empty, snap())
    print(f"{label:16s} 键入 {text!r} 耗时{dt:.2f}s  像素差均值={m[0]:7.3f} 变化比={m[1]:6.3f}%  OCR={read_box(label)!r}")

reset()
print("清空后 OCR =", repr(read_box("clear")))
