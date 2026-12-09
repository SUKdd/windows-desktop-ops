# -*- coding: utf-8 -*-
"""检查输入框当前是空还是有残留内容，并给出结论。会在需要时清空，不发送。"""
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
u32.ShowWindow(cfg["window_hwnd"], 9)
u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"])
time.sleep(0.8)

saved = bw.get_clipboard_text()

def copy_from_box():
    bw.click_at(px, py); time.sleep(0.25)
    bw.ctrl_key(bw.VK_A); time.sleep(0.08)
    bw.ctrl_key(bw.VK_C); time.sleep(0.15)
    return (bw.get_clipboard_text() or "").strip()

# 第一步：证明该字段确实能复制（先放一个哨兵，能复制走就说明 Ctrl+C 有效）
sentinel = "zxsentinel778899"
bw.set_clipboard_text(sentinel)
got = copy_from_box()
copyable = got != sentinel
print(f"1) 该字段是否可复制：{copyable}  （哨兵={sentinel!r} 取回={got!r}）")

# 第二步：再放哨兵复制一次，取回仍是哨兵 => 框内没有可选中的文字 => 空
bw.set_clipboard_text(sentinel)
got2 = copy_from_box()
empty = got2 == sentinel
print(f"2) 输入框是否为空：{empty}  （取回={got2!r}）")

if not empty:
    print("   框内有残留，正在清空……")
    bw.click_at(px, py); time.sleep(0.2)
    bw.ctrl_key(bw.VK_A); time.sleep(0.1)
    bw.tap_key(0x2E); time.sleep(0.25)
    bw.set_clipboard_text(sentinel)
    print("   清空后判定为空：", copy_from_box() == sentinel)

# 交叉验证：OCR 看那一行到底是占位符还是文字
img = bw.grab_region(px - 460, py - 40, 1200, 80)
img.save("logs/_input_state.png")
ocr = bw.Ocr(lambda m: None)
ocr.load("rapidocr")
print("3) 输入框 OCR =", repr(ocr.run(img)), " 图: logs/_input_state.png")

if saved:
    bw.set_clipboard_text(saved)
