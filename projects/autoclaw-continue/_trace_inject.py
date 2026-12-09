# -*- coding: utf-8 -*-
"""比较 keybd_event / SendInput 的 Unicode 键入与 Ctrl+V，用像素差判断是否真的落进输入框。"""
import ctypes, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

PUL = ctypes.POINTER(ctypes.c_ulong)
class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]
class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", PUL)]
class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_ulong), ("wParamL", ctypes.c_ushort), ("wParamH", ctypes.c_ushort)]
class U(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]
class INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", U)]

print("sizeof(INPUT) =", ctypes.sizeof(INPUT), "（x64 应为 40）")
u32.SendInput.argtypes = [ctypes.c_uint, ctypes.POINTER(INPUT), ctypes.c_int]
u32.SendInput.restype = ctypes.c_uint
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
VK_CONTROL = 0x11

def si_unicode(text):
    arr = []
    for ch in text:
        for fl in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
            arr.append(INPUT(type=1, u=U(ki=KEYBDINPUT(0, ord(ch), fl, 0, None))))
    buf = (INPUT * len(arr))(*arr)
    return u32.SendInput(len(arr), buf, ctypes.sizeof(INPUT))

def si_ctrl(vk):
    seq = [INPUT(type=1, u=U(ki=KEYBDINPUT(VK_CONTROL, 0, 0, 0, None))),
           INPUT(type=1, u=U(ki=KEYBDINPUT(vk, 0, 0, 0, None))),
           INPUT(type=1, u=U(ki=KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP, 0, None))),
           INPUT(type=1, u=U(ki=KEYBDINPUT(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0, None)))]
    buf = (INPUT * 4)(*seq)
    return u32.SendInput(4, buf, ctypes.sizeof(INPUT))

with open(bw.CFG_PATH, encoding="utf-8") as f:
    cfg = json.load(f)
px, py = cfg["input_point"]
u32.ShowWindow(cfg["window_hwnd"], 9); u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"]); time.sleep(1.0)

BOX = (px - 460, py - 42, 1300, 84)

def snap():
    a = np.asarray(bw.grab_region(*BOX).convert("L")).astype(np.int16)
    time.sleep(0.15)
    return a

def diff(a, b):
    return float(np.abs(a - b).mean())

def reset():
    bw.click_at(px, py); time.sleep(0.25)
    for _ in range(2):
        bw.ctrl_key(bw.VK_A); time.sleep(0.1); bw.tap_key(0x2E); time.sleep(0.15)

base = snap()
print(f"基线（空框）稳定度：连拍两次差异 = {diff(base, snap()):.3f}")

for name, act in (
    ("keybd_event 键入", lambda: bw.type_unicode("QQQ222")),
    ("SendInput 键入", lambda: si_unicode("QQQ222")),
    ("keybd_event Ctrl+V", None),
    ("SendInput    Ctrl+V", None),
):
    reset()
    empty = snap()
    if "Ctrl+V" in name:
        bw.set_clipboard_text("VVV888")
        time.sleep(0.1)
        (bw.ctrl_key(bw.VK_V) if name.startswith("keybd") else si_ctrl(bw.VK_V))
    else:
        act()
    time.sleep(0.6)
    after = snap()
    print(f"{name:22s} 像素差 = {diff(empty, after):8.3f}")

# 收尾清空
reset()
print("已清空。最终空框像素差 =", round(diff(snap(), snap()), 3))
