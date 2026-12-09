# -*- coding: utf-8 -*-
"""验证发送落点确认逻辑（不发送）。
用法： _input_probe.py <偏移像素>   正数向下、负数向上；0 表示用配置值。
结束后会清空输入框并复查为空。
"""
import ctypes, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

off = int(sys.argv[1]) if len(sys.argv) > 1 else 0
with open(bw.CFG_PATH, encoding="utf-8") as f:
    cfg = json.load(f)
px, py = cfg["input_point"]
py += off

u32.ShowWindow(cfg["window_hwnd"], 9)
u32.BringWindowToTop(cfg["window_hwnd"])
u32.SetForegroundWindow(cfg["window_hwnd"])
time.sleep(0.9)

saved_clip = bw.get_clipboard_text()
reply = cfg.get("reply_text") or "继续"
print(f"配置输入框 {cfg['input_point']}；本次探测点 ({px},{py})  偏移 {off:+d}  回复文本「{reply}」")


class Stub:
    def __init__(self):
        self.cfg = dict(cfg)
        self.cfg["input_point"] = [px, py]
        self.cfg.setdefault("typing", "clipboard")
        self.cfg.setdefault("verify_input", True)

    def log(self, m, tag=""):
        print("    ", m)


st = Stub()
t0 = time.time()
ok = bw.App._write_and_verify(st, reply)
print(f"→ 确认结果 = {ok}   耗时 {time.time()-t0:.2f}s   修正后坐标 = {st.cfg['input_point']}")

# 独立复核：OCR 看输入框那一行现在是什么
ocr = bw.Ocr(lambda m: None)
ocr.load("rapidocr")
img = bw.grab_region(st.cfg["input_point"][0] - 460, st.cfg["input_point"][1] - 40, 1200, 80)
img.save("logs/_input_state.png")
print("   输入框 OCR =", repr(ocr.run(img)))

# 清空
bw.click_at(st.cfg["input_point"][0], st.cfg["input_point"][1])
time.sleep(0.2)
bw.ctrl_key(bw.VK_A); time.sleep(0.1)
bw.tap_key(0x2E); time.sleep(0.3)
sentinel = "zxsentinel778899"
bw.set_clipboard_text(sentinel)
bw.click_at(st.cfg["input_point"][0], st.cfg["input_point"][1]); time.sleep(0.25)
bw.ctrl_key(bw.VK_A); time.sleep(0.08); bw.ctrl_key(bw.VK_C); time.sleep(0.15)
print("   清空后是否为空 =", (bw.get_clipboard_text() or "").strip() == sentinel)

if saved_clip:
    bw.set_clipboard_text(saved_clip)
