# -*- coding: utf-8 -*-
"""注入管线自检：自建 Tk 窗口，点击输入框并键入，验证点击/键入是否真的送达。"""
import ctypes, os, sys, threading, time
import tkinter as tk
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

root = tk.Tk()
root.title("注入自检")
root.geometry("560x200+300+300")
var = tk.StringVar()
ent = tk.Entry(root, textvariable=var, font=("Microsoft YaHei UI", 14), width=30)
ent.pack(pady=50)
lbl = tk.Label(root, text="等待驱动…")
lbl.pack()
root.update()

res = {}

def drive():
    time.sleep(1.5)
    x = root.winfo_rootx() + 280
    y = root.winfo_rooty() + 60
    print(f"窗口原点 {root.winfo_rootx()},{root.winfo_rooty()}   点击 ({x},{y})")
    bw.click_at(x, y)
    time.sleep(0.5)
    res["focus"] = str(root.focus_get())
    print("  点击后焦点 =", res["focus"])
    bw.type_unicode("继续")
    time.sleep(0.5)
    res["text1"] = var.get()
    print("  键入 keybd_event 后 =", repr(res["text1"]))
    bw.ctrl_key(bw.VK_A); time.sleep(0.1); bw.tap_key(0x2E); time.sleep(0.2)
    bw.set_clipboard_text("PASTE中文")
    time.sleep(0.1)
    bw.ctrl_key(bw.VK_V)
    time.sleep(0.5)
    res["text2"] = var.get()
    print("  Ctrl+V 后 =", repr(res["text2"]))
    root.after(0, root.destroy)

threading.Thread(target=drive, daemon=True).start()
root.mainloop()
print("结论：点击送达 =", bool(res.get("focus")), " 键入送达 =", res.get("text1") == "继续",
      " 粘贴送达 =", res.get("text2") == "PASTE中文")
