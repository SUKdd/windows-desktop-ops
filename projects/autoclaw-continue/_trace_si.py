# -*- coding: utf-8 -*-
"""SendInput 键入中文到 AutoClaw 输入框，像素差 + OCR 双重确认。"""
import ctypes, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

PUL = ctypes.POINTER(ctypes.c_ulong)
class KBD(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]
class MI(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]
class HI(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_ulong), ("wParamL", ctypes.c_ushort), ("wParamH", ctypes.c_ushort)]
class UN(ctypes.Union):
    _fields_ = [("ki", KBD), ("mi", MI), ("hi", HI)]
class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", UN)]

u32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]
u32.SendInput.restype = ctypes.c_uint
KEYUP, UNICODE = 0x0002, 0x0004
CONTROL = 0x11

def _send(items):
    buf = (INPUT * len(items))(*items)
    return u32.SendInput(len(items), buf, ctypes.sizeof(INPUT))

def si_text(text, delay=0.004):
    n = 0
    for ch in text:
        n += _send([INPUT(type=1, u=UN(ki=KBD(0, ord(ch), UNICODE, 0, None))),
                    INPUT(type=1, u=UN(ki=KBD(0, ord(ch), UNICODE | KEYUP, 0, None)))])
        time.sleep(delay)
    return n

def si_combo(vk):
    return _send([INPUT(type=1, u=UN(ki=KBD(CONTROL, 0, 0, 0, None))),
                  INPUT(type=1, u=UN(ki=KBD(vk, 0, 0, 0, None))),
                  INPUT(type=1, u=UN(ki=KBD(vk, 0, KEYUP, 0, None))),
                  INPUT(type=1, u=UN(ki=KBD(CONTROL, 0, KEYUP, 0, None)))])

cfg = json.load(open(bw.CFG_PATH, encoding="utf-8"))
px, py = cfg["input_point"]
u32.ShowWindow(cfg["window_hwnd"], 9); u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"]); time.sleep(1.2)

ocr = bw.Ocr(lambda m: None); ocr.load("rapidocr")
BOX = (px - 460, py - 50, 1300, 100)
def snap():
    return np.asarray(bw.grab_region(*BOX).convert("L")).astype(np.int16)
def chg(a, b):
    d = np.abs(a - b); return round(float(d.mean()), 3), round(float((d > 30).mean() * 100), 3)

def clear():
    bw.click_at(px, py); time.sleep(0.3)
    si_combo(bw.VK_A); time.sleep(0.15)
    _send([INPUT(type=1, u=UN(ki=KBD(0x2E, 0, 0, 0, None))),
           INPUT(type=1, u=UN(ki=KBD(0x2E, 0, KEYUP, 0, None)))])
    time.sleep(0.3)

clear()
empty = snap()
print("清空后 OCR =", repr(ocr.run(bw.grab_region(*BOX))))

bw.click_at(px, py); time.sleep(0.4)
t0 = time.time()
n = si_text("继续")
time.sleep(0.8)
print(f"SendInput 键入 继续（{n} 个事件，{time.time()-t0:.2f}s）")
print("  像素差(均值/变化比) =", chg(empty, snap()))
print("  框内 OCR =", repr(ocr.run(bw.grab_region(*BOX))))
bw.grab_region(*BOX).save("logs/_si_typed.png")

clear()
print("清空后 OCR =", repr(ocr.run(bw.grab_region(*BOX))))
