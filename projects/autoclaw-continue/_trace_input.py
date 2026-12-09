# -*- coding: utf-8 -*-
"""逐步追踪：点击输入框后，粘贴到底有没有落进去。每步都截图 OCR 佐证。"""
import ctypes, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

with open(bw.CFG_PATH, encoding="utf-8") as f:
    cfg = json.load(f)
px, py = cfg["input_point"]

ocr = bw.Ocr(lambda m: None); ocr.load("rapidocr")

def box_state(tag):
    img = bw.grab_region(px - 500, py - 45, 1400, 90)
    img.save(f"logs/_trace_{tag}.png")
    print(f"    [{tag}] 框内 OCR = {ocr.run(img)!r}")

u32.ShowWindow(cfg["window_hwnd"], 9)
u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"])
time.sleep(1.0)
print("点击前："); box_state("0before")

print(f"\n--- 点击 ({px},{py}) ---")
bw.click_at(px, py); time.sleep(0.5)
box_state("1clicked")

print("\n--- 再点一次（排除首次点击被窗口激活吃掉）---")
bw.click_at(px, py); time.sleep(0.4)
box_state("2clicked2")

print("\n--- 剪贴板写入自检 ---")
print("    set 返回 =", bw.set_clipboard_text("ZZQ1111"))
print("    读回 =", repr(bw.get_clipboard_text()))

print("\n--- Ctrl+A + Ctrl+V ---")
bw.ctrl_key(bw.VK_A); time.sleep(0.15)
bw.ctrl_key(bw.VK_V); time.sleep(0.6)
box_state("3pasted")
print("    读回剪贴板 =", repr(bw.get_clipboard_text()))

print("\n--- Ctrl+A + Ctrl+C ---")
bw.ctrl_key(bw.VK_A); time.sleep(0.15)
bw.ctrl_key(bw.VK_C); time.sleep(0.4)
print("    复制后剪贴板 =", repr(bw.get_clipboard_text()))

print("\n--- 直接键入（unicode 方式）---")
bw.ctrl_key(bw.VK_A); time.sleep(0.1)
bw.tap_key(0x2E); time.sleep(0.3)
bw.type_unicode("QQQ222"); time.sleep(0.6)
box_state("4typed")

print("\n--- 清空 ---")
bw.click_at(px, py); time.sleep(0.3)
bw.ctrl_key(bw.VK_A); time.sleep(0.15); bw.tap_key(0x2E); time.sleep(0.4)
box_state("5cleared")
