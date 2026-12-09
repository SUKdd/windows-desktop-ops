# -*- coding: utf-8 -*-
"""1) 查 AutoClaw 与本进程的完整性级别；2) 用自建 Tk 窗口验证注入管线是否可用。"""
import ctypes, json, os, sys, time
from ctypes import wintypes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
adv = ctypes.WinDLL("advapi32", use_last_error=True)
k32.OpenProcess.restype = ctypes.c_void_p
k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
k32.GetCurrentProcess.restype = ctypes.c_void_p
adv.OpenProcessToken.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
adv.GetTokenInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p,
                                    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
TOKEN_QUERY = 0x0008
TokenIntegrityLevel = 25

class SID_AND_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Sid", ctypes.c_void_p), ("Attributes", wintypes.DWORD)]
class TOKEN_MANDATORY_LABEL(ctypes.Structure):
    _fields_ = [("Label", SID_AND_ATTRIBUTES)]

def level(handle, own=False):
    tok = ctypes.c_void_p()
    if not adv.OpenProcessToken(handle, TOKEN_QUERY, ctypes.byref(tok)):
        return f"打不开令牌 err={ctypes.get_last_error()}"
    need = wintypes.DWORD()
    adv.GetTokenInformation(tok, TokenIntegrityLevel, None, 0, ctypes.byref(need))
    buf = ctypes.create_string_buffer(need.value)
    if not adv.GetTokenInformation(tok, TokenIntegrityLevel, buf, need.value, ctypes.byref(need)):
        return "取完整性级别失败"
    tml = ctypes.cast(buf, ctypes.POINTER(TOKEN_MANDATORY_LABEL)).contents
    cnt = adv.GetSidSubAuthorityCount(tml.Label.Sid)
    sub = adv.GetSidSubAuthority(tml.Label.Sid, ctypes.c_ubyte(cnt - 1))
    return int(sub)

print("本进程完整性级别 =", level(k32.GetCurrentProcess()))
h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, 29108)
print("AutoClaw 进程句柄 =", h, "err =", ctypes.get_last_error() if not h else 0)
if h:
    print("AutoClaw 完整性级别 =", level(h))
print("（低 < 16384=中 < 196608=高/管理员）")

# ---- 注入管线自检：在自建 Tk 窗口里点一个输入框并键入 ----
print("\n--- 注入管线自检 ---")
import tkinter as tk
root = tk.Tk()
root.title("注入自检")
root.geometry("520x160+200+200")
var = tk.StringVar()
ent = tk.Entry(root, textvariable=var, font=("Microsoft YaHei UI", 14), width=30)
ent.pack(pady=40)
root.update()
root.after(100, lambda: None)

import threading
result = {}
def drive():
    time.sleep(1.2)
    x = root.winfo_rootx() + 260
    y = root.winfo_rooty() + 50
    print(f"    自建窗口位置 {root.winfo_rootx()},{root.winfo_rooty()}，点击 ({x},{y})")
    bw.click_at(x, y)
    time.sleep(0.4)
    bw.type_unicode("继续")
    time.sleep(0.5)
    result["text"] = var.get()
    root.after(0, root.destroy)

threading.Thread(target=drive, daemon=True).start()
root.mainloop()
print("    自建窗口里键入结果 =", repr(result.get("text")))
