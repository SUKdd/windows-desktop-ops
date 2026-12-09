# -*- coding: utf-8 -*-
"""验证 _write_and_verify：写入后回读确认，能自动修正纵向偏移；测完清空不发送。"""
import ctypes
import os
import sys
import time
import tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]

PROBE = "坐标校验XYZ"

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
app._close_preview()

# 故意把输入框位置做偏一点，看能不能自动纠正回来
px, py = app.cfg["input_point"]
app.cfg["input_point"] = [px, py - 40]
app.cfg["reply_text"] = PROBE
app.cfg["restore_clipboard"] = True

print(f"原始定位 {px},{py} -> 故意偏成 {px},{py - 40}")
print("开始写入并回读校验：")
dy = app._write_and_verify(PROBE)
print("返回偏移 =", dy)
print("修正后的输入框位置 =", app.cfg["input_point"])

got = app._read_input_area(app.cfg["input_point"][1])
print("回读内容 =", got[:120])
print("结论：", "通过，写入与回读校验可用" if dy is not None else "失败：一直读不到写入内容")

print("\n清理输入框（Ctrl+A 后删除），不发送")
bw.ctrl_key(bw.VK_A)
time.sleep(0.1)
bw.tap_key(0x2E)
time.sleep(0.6)
print("清空后回读 =", app._read_input_area(app.cfg["input_point"][1])[:60] or "(空)")
root.destroy()
