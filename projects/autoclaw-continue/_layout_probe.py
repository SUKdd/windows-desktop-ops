# -*- coding: utf-8 -*-
"""把目标窗口提到最前，抓干净的画面并输出完整 OCR 布局，用于反推区域自动定位。"""
import ctypes
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

TITLE_KEY = sys.argv[1] if len(sys.argv) > 1 else "AutoClaw"

cands = [w for w in bw.list_windows(60) if TITLE_KEY.lower() in w[1].lower()
         and w[2][2] * w[2][3] > 1_000_000]
print("候选窗口：")
for h, t, r in cands:
    print(f"   pid={bw.window_pid(h):6d} {r[2]}x{r[3]} @{r[0]},{r[1]}  {t[:60]}")
if not cands:
    raise SystemExit("没有候选窗口")

hwnd, title, rect = cands[0]
u32.ShowWindow(hwnd, 9)
u32.BringWindowToTop(hwnd)
u32.SetForegroundWindow(hwnd)
time.sleep(1.5)

rect = bw.window_rect(hwnd)
wx, wy, ww, wh = rect
print(f"\n窗口：{title[:50]}  矩形 {rect}")
img = bw.grab_region(*rect)
print("像素标准差 =", round(float(np.asarray(img).std()), 1))
img.save("logs/_layout.png")

from rapidocr_onnxruntime import RapidOCR

res, _ = RapidOCR()(np.asarray(img.convert("RGB")))
rows = []
for box, text, score in res or []:
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    rows.append((min(ys), min(xs), max(xs), max(ys), text))
rows.sort()
print(f"共 {len(rows)} 行，按 y 排序（坐标为窗口内相对坐标）：\n")
for i, (y0, x0, x1, y1, t) in enumerate(rows):
    print(f"{i:3d} y={y0:6.0f}-{y1:6.0f} x={x0:6.0f}-{x1:6.0f}  {t}")
