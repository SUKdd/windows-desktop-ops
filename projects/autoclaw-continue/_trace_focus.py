# -*- coding: utf-8 -*-
"""每一步都报当前前台窗口，判断按键到底发给了谁。"""
import ctypes, json, os, sys, time
from ctypes import wintypes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]
u32.GetForegroundWindow.restype = ctypes.c_void_p
u32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]

def fg():
    h = u32.GetForegroundWindow()
    n = u32.GetWindowTextLengthW(h or 0)
    b = ctypes.create_unicode_buffer(n + 1)
    u32.GetWindowTextW(h or 0, b, n + 1)
    return h, b.value

with open(bw.CFG_PATH, encoding="utf-8") as f:
    cfg = json.load(f)
target = int(cfg["window_hwnd"])
px, py = cfg["input_point"]
print("目标窗口句柄 =", target)
print("脚本启动时前台 =", fg())

u32.ShowWindow(target, 9); u32.BringWindowToTop(target); u32.SetForegroundWindow(target)
time.sleep(1.0)
print("SetForegroundWindow 后前台 =", fg())

bw.click_at(px, py); time.sleep(0.6)
print(f"点击 ({px},{py}) 后前台 =", fg())

# 用 GetGUIThreadInfo 看键盘焦点在哪个窗口
class GUITHREADINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("hwndActive", ctypes.c_void_p), ("hwndFocus", ctypes.c_void_p),
                ("hwndCapture", ctypes.c_void_p), ("hwndMenuOwner", ctypes.c_void_p),
                ("hwndMoveSize", ctypes.c_void_p), ("hwndCaret", ctypes.c_void_p),
                ("rcCaret", wintypes.RECT)]
gi = GUITHREADINFO(); gi.cbSize = ctypes.sizeof(GUITHREADINFO)
fgh, _ = fg()
tid = u32.GetWindowThreadProcessId(fgh, None)
u32.GetGUIThreadInfo(tid, ctypes.byref(gi))
print(f"  前台线程 tid={tid}  活动窗口={gi.hwndActive}  键盘焦点={gi.hwndFocus}  插入符窗口={gi.hwndCaret}")
print(f"  rcCaret={gi.rcCaret.left},{gi.rcCaret.top},{gi.rcCaret.right},{gi.rcCaret.bottom}")

print("\n--- 前台窗口下的实际可编辑控件（EnumChild 无效，Electron 是单窗口，看插入符即可）---")
print("示例：插入符坐标应落在输入框附近，约", (px, py))
