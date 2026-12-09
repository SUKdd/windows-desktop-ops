# -*- coding: utf-8 -*-
"""安全验证输入框坐标与粘贴通路：粘一段校验文字 -> 读回确认 -> 清空，不发送。"""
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

PROBE = "坐标校验ABC"

hwnd, title, rect = next(w for w in bw.list_windows(60)
                         if "autoclaw" in w[1].lower() and w[2][2] * w[2][3] > 1_000_000)
u32.SetForegroundWindow(hwnd)
time.sleep(1.0)

root = tk.Tk()
root.withdraw()
app = bw.App(root)
app.cfg["window_hwnd"] = int(hwnd)
app.cfg["window_title"] = title
app.v_follow.set(True)
app.cfg["follow_window"] = True
app.auto_locate()
px, py = app.cfg["input_point"]
print("输入框坐标：", px, py)

# 抓输入框附近一小块，作为前后对照
wx, wy, ww, wh = bw.window_rect(hwnd)
probe_box = (wx + 950, py - 60, 1200, 130)


def read_input(engine):
    img = bw.grab_region(*probe_box)
    text = engine.run(img)
    return " ".join(text.split())


engine = bw.Ocr(lambda m: print("   ", m))
engine.load()

print("\n--- 粘贴前 ---")
before = read_input(engine)
print("   ", before or "(空)")

print("\n执行：点击输入框 -> Ctrl+A -> 粘贴校验文字")
bw.click_at(px, py)
time.sleep(0.25)
bw.ctrl_key(bw.VK_A)
time.sleep(0.1)
backup = bw.get_clipboard_text()
ok = bw.set_clipboard_text(PROBE)
print("   写剪贴板：", ok)
time.sleep(0.1)
bw.ctrl_key(bw.VK_V)
time.sleep(0.8)

after_raw = read_input(engine)
print("--- 粘贴后 ---")
print("   ", after_raw or "(空)")

norm = bw.normalize(after_raw)
clean = norm.replace(" ", "")
hit = bw.normalize(PROBE) in clean or "坐标校验" in clean or "ABC" in clean
print("\n结论：", "通过，输入框坐标与粘贴通路正常" if hit else "未读到校验文字，坐标可能偏了")

print("\n清理：Ctrl+A 后删除，恢复正常状态")
bw.ctrl_key(bw.VK_A)
time.sleep(0.1)
bw.tap_key(0x2E)   # VK_DELETE
time.sleep(0.5)
print("   ", read_input(engine) or "(已清空)")
bw.set_clipboard_text(backup)
root.destroy()
