# -*- coding: utf-8 -*-
"""
灵宝混音器
把「你的真实麦克风」和「合成台词」实时混成一路，写进虚拟声卡（VB-CABLE）。
游戏里把麦克风选成 CABLE Output，就能既听到你说话、又听到台词。

Ctrl+Q 开关台词注入（关掉时麦克风照常透传，不影响你说话）
Ctrl+Alt+Q 退出

为什么用两条独立的流：WASAPI 独占要求输入输出同格式，而 CABLE 与实体麦克风的
原生格式对不上（麦克风 192k / CABLE 48k）。拆成两条流各跑各的，中间用一个环形缓冲
对接，就不受采样率一致的限制。
"""

import os
import sys
import json
import time
import wave
import shutil
import random
import ctypes
import tempfile
import ctypes.wintypes as wt
import threading

import numpy as np
import sounddevice as sd

BASE = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(BASE, "audio_mix")
MANIFEST = os.path.join(AUDIO_DIR, "manifest.json")

CONFIG = {
    # 每句都必须以唤醒词开头，否则灵宝听不见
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
    "wake_word": "灵宝灵宝",
    "interval": 5.0,
    "voice_keyword": "Huihui",
    "voice_rate": 2,          # 正文语速
    "voice_rate_wake": 0,     # 唤醒词单独合成，放慢一档，提高唤醒率
    "pad_lead_ms": 250,       # 段首静音，避免上一句尾音糊住唤醒词
    "gap_ms": 80,             # 唤醒词与正文之间的空隙
    "pad_tail_ms": 150,
    "mic_name": "麦克风 (High Definition Audio",
    "virtual_out": "CABLE Input",
    "samplerate": 48000,
    "in_blocksize": 1024,
    "out_blocksize": 512,
    "max_latency_ms": 150,
    "mic_gain": 1.0,
    "tts_gain": 0.8,
}

user32 = ctypes.windll.user32
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
VK_Q = 0x51
WM_HOTKEY = 0x0312
HK_TOGGLE, HK_QUIT = 1, 2


# ---------------- 设备选择 ----------------
def find_output(spec, sr):
    """虚拟声卡优先 WASAPI。"""
    devs = sd.query_devices()
    apis = sd.query_hostapis()
    cands = []
    for i, d in enumerate(devs):
        if d["max_output_channels"] > 0 and spec.lower() in d["name"].lower():
            api = apis[d["hostapi"]]["name"]
            cands.append((0 if "WASAPI" in api else 1, i, d["name"], api))
    cands.sort()
    for _, idx, name, api in cands:
        if _probe_out(idx, sr):
            print(f"[设备] 输出 -> {name} ({api}) @ {sr} Hz")
            return idx
    return None


def find_input(spec, sr):
    """实体麦克风优先 DirectSound / MME（它们在驱动层做采样率转换）。"""
    devs = sd.query_devices()
    apis = sd.query_hostapis()
    order = {"Windows DirectSound": 0, "MME": 1, "Windows WASAPI": 2}
    cands = []
    for i, d in enumerate(devs):
        if d["max_input_channels"] > 0 and spec.lower() in d["name"].lower():
            api = apis[d["hostapi"]]["name"]
            cands.append((order.get(api, 3), i, d["name"], api))
    cands.sort()
    for _, idx, name, api in cands:
        if _probe_in(idx, sr):
            print(f"[设备] 输入 -> {name} ({api}) @ {sr} Hz")
            return idx
    return None


def _probe_out(idx, sr):
    try:
        s = sd.OutputStream(device=idx, samplerate=sr, channels=1,
                            dtype="float32", blocksize=512, callback=lambda *a: None)
        s.close()
        return True
    except Exception:
        return False


def _probe_in(idx, sr):
    try:
        s = sd.InputStream(device=idx, samplerate=sr, channels=1,
                           dtype="float32", blocksize=1024, callback=lambda *a: None)
        s.close()
        return True
    except Exception:
        return False


# ---------------- 台词合成 ----------------
def _signature():
    """台词/语速/留白任何一项变了，就全部重新合成。"""
    return json.dumps({
        "v": 3,
        "phrases": CONFIG["phrases"],
        "wake": CONFIG["wake_word"],
        "rate": CONFIG["voice_rate"],
        "rate_wake": CONFIG["voice_rate_wake"],
        "pad": [CONFIG["pad_lead_ms"], CONFIG["gap_ms"], CONFIG["pad_tail_ms"]],
        "voice": CONFIG["voice_keyword"],
        "sr": 48000,
    }, ensure_ascii=False, sort_keys=True)


def _read_manifest():
    try:
        with open(MANIFEST, "r", encoding="utf-8") as f:
            return json.load(f).get("sig", "")
    except Exception:
        return ""


def _nuke_clips():
    for i in range(64):
        p = os.path.join(AUDIO_DIR, f"p{i}_48000.wav")
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass


def _speak_to(voice, text, path, rate):
    """把一段文字合成到 wav（48k 16bit mono）。"""
    import win32com.client as wc

    voice.Rate = rate
    st = wc.Dispatch("SAPI.SpFileStream")
    st.Format.Type = 39  # 48kHz 16bit mono
    st.Open(path, 3, False)
    voice.AudioOutputStream = st
    voice.Speak(text)
    st.Close()


def _silence(ms, sr):
    return np.zeros(int(sr * ms / 1000), dtype=np.float32)


def _trim(x, thresh=0.005, keep_ms=20, sr=48000):
    """
    SAPI 每段开头补 150 ms、结尾补 700 ms 静音。整句因此被撑到 4 秒以上，
    间隔 5 秒几乎没有空档，唤醒词会粘在上一句尾音上。这里把首尾静音裁掉。
    """
    idx = np.where(np.abs(x) > thresh)[0]
    if not len(idx):
        return x
    k = int(sr * keep_ms / 1000)
    a = max(0, idx[0] - k)
    b = min(len(x), idx[-1] + k)
    y = x[a:b].copy()
    # 5 ms 淡入淡出，避免硬切产生咔声
    f = min(int(sr * 0.005), len(y) // 2)
    if f > 0:
        ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
        y[:f] *= ramp
        y[-f:] *= ramp[::-1]
    return y


def _write_wav(path, data):
    pcm = np.clip(data, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(48000)
        f.writeframes(pcm.tobytes())


def _build_clip(voice, text, path):
    """
    拆成「唤醒词 + 正文」两段分别合成再拼接：
    唤醒词单独放慢到 rate=0，正文保持原速。整句一口气读完时语速太快，
    灵宝常抓不住开头两个字，这是主要的失败原因。
    前后各补静音，保证唤醒词的起音是干净的。
    """
    wake = CONFIG["wake_word"]
    body = text
    if body.startswith(wake):
        body = body[len(wake):].lstrip("，,、 。")

    tmp = tempfile.mkdtemp(prefix="lingbao_")
    try:
        parts = [_silence(CONFIG["pad_lead_ms"], 48000)]
        pa = os.path.join(tmp, "wake.wav")
        _speak_to(voice, wake, pa, CONFIG["voice_rate_wake"])
        parts.append(_trim(load_wav(pa, 48000)))
        if body:
            pb = os.path.join(tmp, "body.wav")
            _speak_to(voice, body, pb, CONFIG["voice_rate"])
            parts.append(_silence(CONFIG["gap_ms"], 48000))
            parts.append(_trim(load_wav(pb, 48000)))
        parts.append(_silence(CONFIG["pad_tail_ms"], 48000))
        _write_wav(path, np.concatenate(parts))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def synth_wavs():
    import win32com.client as wc

    os.makedirs(AUDIO_DIR, exist_ok=True)
    sig = _signature()
    if _read_manifest() != sig:
        _nuke_clips()

    need = [(i, t, os.path.join(AUDIO_DIR, f"p{i}_48000.wav"))
            for i, t in enumerate(CONFIG["phrases"])]
    todo = [x for x in need if not (os.path.exists(x[2]) and os.path.getsize(x[2]) > 1000)]
    if not todo:
        return

    voice = wc.Dispatch("SAPI.SpVoice")
    kw = CONFIG["voice_keyword"].lower()
    for v in voice.GetVoices():
        if kw in v.GetDescription().lower():
            voice.Voice = v
            print(f"[合成] 语音：{v.GetDescription()}")
            break

    for i, text, p in todo:
        _build_clip(voice, text, p)
        print(f"[合成] p{i} <- {text}")

    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump({"sig": sig}, f, ensure_ascii=False, indent=2)


def load_wav(path, target_sr):
    with wave.open(path, "rb") as f:
        ch, sw, sr = f.getnchannels(), f.getsampwidth(), f.getframerate()
        raw = f.readframes(f.getnframes())
    if sw != 2:
        raise RuntimeError("需要 16 位音频")
    d = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        d = d.reshape(-1, ch).mean(axis=1)
    if sr != target_sr:
        n = int(round(len(d) * target_sr / sr))
        d = np.interp(np.linspace(0, len(d) - 1, n), np.arange(len(d)), d).astype(np.float32)
    return d


# ---------------- 环形缓冲 ----------------
class Ring:
    def __init__(self, capacity):
        self.n = capacity
        self.buf = np.zeros(capacity, dtype=np.float32)
        self.w = 0
        self.r = 0

    def write(self, x):
        n = len(x)
        if n > self.n:
            x, n = x[-self.n:], self.n
        end = (self.w + n) % self.n
        if end > self.w:
            self.buf[self.w:end] = x
        else:
            first = self.n - self.w
            self.buf[self.w:] = x[:first]
            self.buf[:end] = x[first:]
        self.w = end

    def avail(self):
        return (self.w - self.r) % self.n

    def read(self, n):
        out = np.zeros(n, dtype=np.float32)
        a = min(n, self.avail())
        if a:
            end = (self.r + a) % self.n
            if end > self.r:
                out[:a] = self.buf[self.r:end]
            else:
                first = self.n - self.r
                out[:first] = self.buf[self.r:]
                out[first:a] = self.buf[:end]
            self.r = end
        return out

    def clamp(self, max_frames):
        a = self.avail()
        if a > max_frames:
            self.r = (self.w - max_frames) % self.n


class Mixer:
    def __init__(self, sr):
        self.sr = sr
        self.ring = Ring(sr * 2)
        self.lock = threading.Lock()
        self.clip = None
        self.pos = 0
        self.enabled = False
        self.last_idx = -1
        self.bag = []
        self.count = 0
        self.clips = [load_wav(os.path.join(AUDIO_DIR, f"p{i}_48000.wav"), sr)
                      for i in range(len(CONFIG["phrases"]))]
        self.max_lat = int(sr * CONFIG["max_latency_ms"] / 1000)

    def in_cb(self, indata, frames, t, status):
        self.ring.write(indata[:, 0] * CONFIG["mic_gain"])

    def out_cb(self, outdata, frames, t, status):
        self.ring.clamp(self.max_lat)
        out = self.ring.read(frames)
        with self.lock:
            if self.clip is not None:
                seg = self.clip[self.pos:self.pos + frames]
                if len(seg):
                    out[:len(seg)] += seg * CONFIG["tts_gain"]
                self.pos += frames
                if self.pos >= len(self.clip):
                    self.clip = None
                    self.pos = 0
        np.clip(out, -1.0, 1.0, out=out)
        outdata[:, 0] = out

    def _next(self):
        """
        洗完一轮再洗一轮，保证 8 句都能轮到，不会连着重复同一句。
        """
        n = len(self.clips)
        if n == 1:
            return 0
        if not self.bag:
            bag = list(range(n))
            random.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self.last_idx:
                bag[0], bag[-1] = bag[-1], bag[0]
            self.bag = bag
        i = self.bag.pop()
        self.last_idx = i
        return i

    def scheduler(self, stop_evt):
        next_at = time.monotonic()
        while not stop_evt.is_set():
            if self.enabled and self.clip is None:   # 上一段没播完就不插新的
                idx = self._next()
                with self.lock:
                    self.clip = self.clips[idx]
                    self.pos = 0
                self.count += 1
                print(f"  {time.strftime('%H:%M:%S')}  第 {self.count} 次  ->  {CONFIG['phrases'][idx]}")
            next_at += CONFIG["interval"]
            d = next_at - time.monotonic()
            if d < 0:
                next_at = time.monotonic()
                d = 0
            stop_evt.wait(d)


def main():
    if "--list" in sys.argv:
        apis = sd.query_hostapis()
        for i, d in enumerate(sd.query_devices()):
            tag = []
            if d["max_input_channels"]:
                tag.append(f"in{d['max_input_channels']}")
            if d["max_output_channels"]:
                tag.append(f"out{d['max_output_channels']}")
            print(f"{i:3d}  {d['name']}  [{apis[d['hostapi']]['name']}]  {'/'.join(tag)}  sr={d['default_samplerate']:.0f}")
        return

    sr = int(CONFIG["samplerate"])
    if "--rate" in sys.argv:
        sr = int(sys.argv[sys.argv.index("--rate") + 1])

    out_idx = find_output(CONFIG["virtual_out"], sr)
    if out_idx is None:
        print(f"[错误] 打不开含 \"{CONFIG['virtual_out']}\" 的输出设备。先确认 VB-CABLE 已装。")
        return
    in_idx = find_input(CONFIG["mic_name"], sr)
    if in_idx is None:
        print(f"[错误] 找不到可用麦克风（含 \"{CONFIG['mic_name']}\"）。用 --list 看设备名后改 CONFIG。")
        return

    synth_wavs()
    mixer = Mixer(sr)
    stop_evt = threading.Event()

    in_stream = sd.InputStream(device=in_idx, samplerate=sr, channels=1, dtype="float32",
                               blocksize=CONFIG["in_blocksize"], callback=mixer.in_cb)
    out_stream = sd.OutputStream(device=out_idx, samplerate=sr, channels=1, dtype="float32",
                                 blocksize=CONFIG["out_blocksize"], callback=mixer.out_cb)

    with in_stream, out_stream:
        threading.Thread(target=mixer.scheduler, args=(stop_evt,), daemon=True).start()
        if "--auto" in sys.argv:
            mixer.enabled = True

        if not user32.RegisterHotKey(None, HK_TOGGLE, MOD_CONTROL | MOD_NOREPEAT, VK_Q):
            print("[错误] Ctrl+Q 注册失败，被别的程序占了")
            return
        user32.RegisterHotKey(None, HK_QUIT, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, VK_Q)

        print("=" * 58)
        print("  灵宝混音器   麦克风 + 台词 实时混合")
        print(f"  {sr} Hz   间隔 {CONFIG['interval']:g} 秒   缓冲上限 {CONFIG['max_latency_ms']} ms")
        print(f"  台词 {len(CONFIG['phrases'])} 句   唤醒词「{CONFIG['wake_word']}」前置")
        print("  Ctrl+Q      开 / 关台词注入（关闭时麦克风照常透传）")
        print("  Ctrl+Alt+Q  退出")
        print("=" * 58)

        msg = wt.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
                if msg.message != WM_HOTKEY:
                    continue
                if msg.wParam == HK_TOGGLE:
                    mixer.enabled = not mixer.enabled
                    print("[开启] 台词开始注入" if mixer.enabled else "[关闭] 只透传麦克风")
                elif msg.wParam == HK_QUIT:
                    break
        except KeyboardInterrupt:
            pass
        finally:
            stop_evt.set()
            user32.UnregisterHotKey(None, HK_TOGGLE)
            user32.UnregisterHotKey(None, HK_QUIT)
            print("[退出]")


if __name__ == "__main__":
    main()
