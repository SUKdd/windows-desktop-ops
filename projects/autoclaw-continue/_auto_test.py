# -*- coding: utf-8 -*-
"""拿真实窗口验证「自动定位」：跑一遍定位，再对定位出来的区域做识别与匹配。"""
import ctypes
import os
import sys
import time
import tkinter as tk

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]

KEY = sys.argv[1] if len(sys.argv) > 1 else "AutoClaw"
cands = [w for w in bw.list_windows(60)
         if KEY.lower() in w[1].lower() and w[2][2] * w[2][3] > 1_000_000]
if not cands:
    raise SystemExit(f"没有标题含「{KEY}」的大窗口")
hwnd, title, rect = cands[0]
u32.SetForegroundWindow(hwnd)
time.sleep(1.2)
print("目标窗口：", title[:50], rect)

root = tk.Tk()
root.withdraw()
app = bw.App(root)
app.cfg["window_hwnd"] = int(hwnd)
app.cfg["window_title"] = title
app.v_follow.set(True)
app.cfg["follow_window"] = True

app.auto_locate()
root.update()
print("\n定位结果：")
print("  roi        =", app.cfg["roi"])
print("  input_point=", app.cfg["input_point"])
print("  roi_rel    =", [round(v, 4) for v in app.cfg["roi_rel"]] if app.cfg["roi_rel"] else None)

roi = app.cfg["roi"]
img = bw.grab_region(*roi)
print("\n区域画面：", img.size, "std =", round(float(np.asarray(img).std()), 1))
img.save("logs/_auto_roi.png")

engine = bw.Ocr(lambda m: print("   ", m))
engine.load()
text = engine.run(img)
kw, count = app.scan_hits(text, app.cfg["keywords"], app.cfg["fuzzy"])
print(f"识别 {len([l for l in text.splitlines() if l.strip()])} 行，命中 {count} 处「{kw}」")
print("\n识别到的前 12 行：")
for line in [l for l in text.splitlines() if l.strip()][:12]:
    print("   ", line)
hits = [l for l in text.splitlines() if kw and kw in l]
print("\n命中的行：")
for line in hits:
    print("   ", line)

import busy_watch  # noqa: E402

root.destroy()
print("\n完成")
