# -*- coding: utf-8 -*-
"""
灵宝喊话器
Ctrl+Q 开关；开启后每 N 秒随机播一句预设台词。

依赖：sounddevice（已装）、numpy、pywin32（SAPI 语音合成）
"""

import os
import sys
import time
import wave
import random
import ctypes
import ctypes.wintypes as wt
import threading

import numpy as np
import sounddevice as sd

BASE = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(BASE, "audio")

CONFIG = {
    "phrases": [
        "灵宝灵宝，帮我嘲讽对面",
        "灵宝灵宝，让对面投降",
        "灵宝灵宝，帮我嘲讽对面打野",
        "灵宝灵宝，帮我嘲讽对面对抗路",
        "灵宝灵宝，帮我嘲讽对面中路",
        "灵宝灵宝，帮我嘲讽对面辅助",
        "灵宝灵宝，帮我嘲讽对面射手",
        "灵宝灵宝，先把他们名字列出来再嘲讽对面",
    ],
    "interval": 5.0,
    "voice_keyword": "Huihui",
    "voice_rate": 2,
    "output_device": None,
    "volume": 1.0,
    "shuffle_no_repeat": True,
}

# ---------------- 快捷键 ----------------
user32 = ctypes.windll.user32
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_Q = 0x51
WM_HOTKEY = 0x0312

HOTKEY_TOGGLE = 1
HOTKEY_QUIT = 2


def resolve_device(spec):
    """spec 为 None 用系统默认；为字符串则按设备名子串匹配，优先 WASAPI。"""
    if spec is None:
        return None
    devs = sd.query_devices()
    apis = sd.query_hostapis()
    hits = []
    for i, d in enumerate(devs):
        if d["max_output_channels"] <= 0:
            continue
        if spec.lower() in d["name"].lower():
            api = apis[d["hostapi"]]["name"]
            hits.append((0 if "WASAPI" in api else 1, i, d["name"], api))
    if not hits:
        return None
    hits.sort()
    _, idx, name, api = hits[0]
    print(f"[设备] {name} ({api})")
    return idx


def build_wavs():
    """把台词合成 WAV，缓存在 audio/ 下。"""
    import win32com.client as wc

    os.makedirs(AUDIO_DIR, exist_ok=True)
    tasks = []
    for i, text in enumerate(CONFIG["phrases"]):
        path = os.path.join(AUDIO_DIR, f"phrase_{i}.wav")
        if not (os.path.exists(path) and os.path.getsize(path) > 1000):
            tasks.append((text, path))

    if not tasks:
        return

    voice = wc.Dispatch("SAPI.SpVoice")
    keyword = CONFIG["voice_keyword"].lower()
    picked = None
    for v in voice.GetVoices():
        desc = v.GetDescription()
        if keyword in desc.lower():
            picked = desc
            voice.Voice = v
            break
    print(f"[合成] 使用语音：{picked or '系统默认'}")

    voice.Rate = CONFIG["voice_rate"]

    for text, path in tasks:
        stream = wc.Dispatch("SAPI.SpFileStream")
        stream.Format.Type = 22  # SAFT22kHz16BitMono
        stream.Open(path, 3, False)
        voice.AudioOutputStream = stream
        voice.Speak(text)
        stream.Close()
        print(f"[合成] {os.path.basename(path)} <- {text}")


def load_wav(path):
    with wave.open(path, "rb") as f:
        ch = f.getnchannels()
        sw = f.getsampwidth()
        sr = f.getframerate()
        raw = f.readframes(f.getnframes())
    if sw != 2:
        raise RuntimeError(f"{path} 不是 16 位音频")
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        data = data.reshape(-1, ch)
    return data, sr


class Shouter:
    def __init__(self, device):
        self.device = device
        self.clips = []
        for i in range(len(CONFIG["phrases"])):
            self.clips.append(load_wav(os.path.join(AUDIO_DIR, f"phrase_{i}.wav")))
        self.stop_evt = threading.Event()
        self.thread = None
        self.running = False
        self.last_index = -1
        self.count = 0
        self.lock = threading.Lock()

    def _next_clip(self):
        n = len(self.clips)
        if n == 1:
            return 0
        if CONFIG["shuffle_no_repeat"]:
            idx = random.randrange(n - 1)
            if idx >= self.last_index >= 0:
                idx += 1
        else:
            idx = random.randrange(n)
        self.last_index = idx
        return idx

    def _loop(self):
        next_at = time.monotonic()
        while not self.stop_evt.is_set():
            idx = self._next_clip()
            data, sr = self.clips[idx]
            try:
                sd.play(data * CONFIG["volume"], sr, device=self.device)
                sd.wait()
            except Exception as e:
                print(f"[错误] 播放失败：{e}")
                self.stop_evt.wait(2.0)
            with self.lock:
                self.count += 1
                n = self.count
            print(f"  {time.strftime('%H:%M:%S')}  第 {n} 次  ->  {CONFIG['phrases'][idx]}")
            next_at += CONFIG["interval"]
            delay = next_at - time.monotonic()
            if delay < 0:
                next_at = time.monotonic()
                delay = 0
            self.stop_evt.wait(delay)

    def start(self):
        if self.running:
            return
        self.stop_evt.clear()
        with self.lock:
            self.count = 0
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        self.running = True
        print(f"[开启] 每 {CONFIG['interval']:g} 秒一次，Ctrl+Q 关闭")

    def stop(self):
        if not self.running:
            return
        self.stop_evt.set()
        if self.thread:
            self.thread.join(timeout=3)
        self.running = False
        print("[关闭] 已停止")


def main():
    if "--list" in sys.argv:
        apis = sd.query_hostapis()
        for i, d in enumerate(sd.query_devices()):
            if d["max_output_channels"] > 0:
                print(f"{i:3d}  {d['name']}  [{apis[d['hostapi']]['name']}]")
        return

    build_wavs()
    device = resolve_device(CONFIG["output_device"])
    if device is None and CONFIG["output_device"]:
        print(f"[警告] 没找到含 \"{CONFIG['output_device']}\" 的播放设备，改用系统默认")
    shouter = Shouter(device)

    if "--test" in sys.argv:
        for i, (data, sr) in enumerate(shouter.clips):
            print(f"[试听] {CONFIG['phrases'][i]}")
            sd.play(data, sr, device=device)
            sd.wait()
            time.sleep(0.5)
        return

    if not user32.RegisterHotKey(None, HOTKEY_TOGGLE, MOD_CONTROL | MOD_NOREPEAT, VK_Q):
        print("[错误] Ctrl+Q 注册失败，可能已被其他程序占用")
        return
    if not user32.RegisterHotKey(None, HOTKEY_QUIT, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_Q):
        print("[提示] Ctrl+Alt+Q 注册失败，退出请直接关闭窗口")

    print("=" * 52)
    print("  灵宝喊话器")
    print(f"  台词：{len(CONFIG['phrases'])} 句，间隔 {CONFIG['interval']:g} 秒，随机不连发")
    print("  Ctrl+Q        开 / 关")
    print("  Ctrl+Alt+Q    退出")
    print("=" * 52)

    msg = wt.MSG()
    try:
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            if msg.message != WM_HOTKEY:
                continue
            if msg.wParam == HOTKEY_TOGGLE:
                shouter.stop() if shouter.running else shouter.start()
            elif msg.wParam == HOTKEY_QUIT:
                break
    except KeyboardInterrupt:
        pass
    finally:
        shouter.stop()
        user32.UnregisterHotKey(None, HOTKEY_TOGGLE)
        user32.UnregisterHotKey(None, HOTKEY_QUIT)
        print("[退出]")


if __name__ == "__main__":
    main()
