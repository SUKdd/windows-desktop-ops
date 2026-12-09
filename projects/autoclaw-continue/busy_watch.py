# -*- coding: utf-8 -*-
"""
AutoClaw 繁忙自动续跑  busy_watch.py

流程：定时截取指定屏幕区域 -> OCR 识别 -> 归一化比对关键词 -> 命中则向输入框发送「继续」

识别引擎：优先 RapidOCR（如已安装），否则使用 Windows 系统 OCR（zh-Hans）。
"""

from __future__ import annotations

import ctypes
import datetime
import json
import os
import queue
import random
import re
import sys
import threading
import time
import traceback

# ---------------------------------------------------------------- DPI 感知
# 必须在建窗口与截图之前设置，否则逻辑坐标与物理像素不一致，点击会偏
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # PER_MONITOR_AWARE_V2
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageGrab

BASE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE, "config.json")
LOG_DIR = os.path.join(BASE, "logs")

u32 = ctypes.WinDLL("user32", use_last_error=True)
k32 = ctypes.WinDLL("kernel32", use_last_error=True)

u32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
u32.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ulong, ctypes.c_void_p]
u32.mouse_event.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
u32.OpenClipboard.argtypes = [ctypes.c_void_p]
u32.GetClipboardData.argtypes = [ctypes.c_uint]
u32.GetClipboardData.restype = ctypes.c_void_p
u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
u32.SetClipboardData.restype = ctypes.c_void_p
u32.GetWindowTextLengthW.argtypes = [ctypes.c_void_p]
u32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
u32.IsWindowVisible.argtypes = [ctypes.c_void_p]
u32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int * 4)]
u32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
k32.GlobalAlloc.restype = ctypes.c_void_p
k32.GlobalLock.argtypes = [ctypes.c_void_p]
k32.GlobalLock.restype = ctypes.c_void_p
k32.GlobalUnlock.argtypes = [ctypes.c_void_p]

CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002

VK_CONTROL = 0x11
VK_A = 0x41
VK_C = 0x43
VK_V = 0x56
VK_RETURN = 0x0D
VK_END = 0x23
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

DEFAULT_KEYWORDS = [
    "系统繁忙",
    "服务繁忙",
    "服务器繁忙",
    "繁忙",
    "请稍后重试",
    "稍后重试",
    "稍后再试",
    "使用人数较多",
    "人数较多",
    "请求过多",
    "服务不可用",
]

# 排除词：行里出现这些就不算命中。繁忙提示旁边常年挂着一张会员推广卡片
# （「无需排队享高峰优先处理」），不排掉的话「排队」这类词会一直误触发。
#
# 只收推广卡片独有的字样。别写「优先处理权益」「升级连续包月」这类词——
# 真繁忙提示自己就长这样：「…系统繁忙，请稍后重试，或升级为连续包月会员，
# 享优先处理权益」，写上就会把真命中一起排掉（实测踩过）。
DEFAULT_EXCLUDE = [
    "无需排队",
    "超值套餐",
    "专属折扣",
    "低至￥",
    "低至¥",
]

DEFAULT_CFG = {
    "roi": None,
    "input_point": None,
    "send_point": None,
    "keywords": DEFAULT_KEYWORDS,
    "exclude": DEFAULT_EXCLUDE,
    "interval": 2.5,
    "cooldown": 25.0,
    "bottom_only": False,
    "bottom_ratio": 0.45,
    "fuzzy": 0.85,
    "engine": "auto",
    "reply_text": "继续",
    "send_by": "enter",
    "typing": "clipboard",
    "dry_run": False,
    "restore_clipboard": True,
    "verify_input": True,
    "input_left": None,
    "follow_window": False,
    "window_title": "",
    "window_hwnd": 0,
    "roi_rel": None,
    "input_rel": None,
    "send_rel": None,
}


# ---------------------------------------------------------------- 基础操作
def now_str() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def click_at(x: int, y: int) -> None:
    u32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    u32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, None)
    time.sleep(0.03)
    u32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, None)


def tap_key(vk: int) -> None:
    u32.keybd_event(vk, 0, 0, None)
    time.sleep(0.02)
    u32.keybd_event(vk, 0, KEYEVENTF_KEYUP, None)


def ctrl_key(vk: int) -> None:
    u32.keybd_event(VK_CONTROL, 0, 0, None)
    time.sleep(0.02)
    tap_key(vk)
    time.sleep(0.02)
    u32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, None)


def type_unicode(text: str) -> None:
    """逐字符按 Unicode 键入，绕过输入法。"""
    for ch in text:
        code = ord(ch)
        if code > 0xFFFF:
            continue
        u32.keybd_event(0, code, KEYEVENTF_UNICODE, None)
        time.sleep(0.01)
        u32.keybd_event(0, code, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, None)
        time.sleep(0.01)


def get_clipboard_text() -> str:
    for _ in range(5):
        if u32.OpenClipboard(None):
            try:
                h = u32.GetClipboardData(CF_UNICODETEXT)
                if not h:
                    return ""
                p = k32.GlobalLock(h)
                if not p:
                    return ""
                try:
                    return ctypes.c_wchar_p(p).value or ""
                finally:
                    k32.GlobalUnlock(h)
            finally:
                u32.CloseClipboard()
        time.sleep(0.05)
    return ""


def set_clipboard_text(text: str) -> bool:
    buf = ctypes.create_unicode_buffer(text)
    size = ctypes.sizeof(buf)
    for _ in range(5):
        if u32.OpenClipboard(None):
            try:
                u32.EmptyClipboard()
                h = k32.GlobalAlloc(GMEM_MOVEABLE, size)
                if not h:
                    return False
                p = k32.GlobalLock(h)
                if not p:
                    return False
                ctypes.memmove(p, buf, size)
                k32.GlobalUnlock(h)
                if not u32.SetClipboardData(CF_UNICODETEXT, h):
                    return False
                return True
            finally:
                u32.CloseClipboard()
        time.sleep(0.05)
    return False


def virtual_screen() -> tuple[int, int, int, int]:
    return (u32.GetSystemMetrics(76), u32.GetSystemMetrics(77),
            u32.GetSystemMetrics(78), u32.GetSystemMetrics(79))


def grab_region(x, y, w, h) -> Image.Image:
    box = (int(x), int(y), int(x + w), int(y + h))
    try:
        return ImageGrab.grab(bbox=box, all_screens=True)
    except TypeError:
        return ImageGrab.grab(bbox=box)


def window_rect(hwnd):
    r = (ctypes.c_int * 4)()
    if u32.GetWindowRect(hwnd, r):
        return r[0], r[1], r[2] - r[0], r[3] - r[1]
    return None


def window_pid(hwnd) -> int:
    pid = ctypes.c_ulong()
    u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def list_windows(limit: int = 60, exclude=()):
    """列出可见且足够大的顶层窗口，按面积降序；排除自身进程的窗口。"""
    me = os.getpid()
    found = []

    def cb(hwnd, _):
        if not u32.IsWindowVisible(hwnd) or hwnd in exclude:
            return True
        if window_pid(hwnd) == me:
            return True
        n = u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(hwnd, buf, n + 1)
        rect = window_rect(hwnd)
        if not rect or rect[2] < 200 or rect[3] < 150:
            return True
        found.append((hwnd, buf.value, rect))
        return True

    u32.EnumWindows(WNDENUMPROC(cb), None)
    found.sort(key=lambda t: t[2][2] * t[2][3], reverse=True)
    return found[:limit]


# ---------------------------------------------------------------- 文本归一化
def normalize(s: str) -> str:
    """去掉所有空白与常见 OCR 噪声，统一大小写。"""
    if not s:
        return ""
    s = re.sub(r"[\s\u3000\u200b\u200e\u200f]+", "", s)
    s = s.replace("，", ",").replace("。", ".").replace("：", ":")
    return s.lower()


def fuzzy_contains(text: str, kw: str, thresh: float) -> bool:
    """text 中是否存在与 kw 相似度 >= thresh 的等长窗口（按逐位相同字符计数）。

    不足 4 字的短词只做精确匹配，避免噪声。
    """
    n, m = len(text), len(kw)
    if m == 0 or n < m:
        return False
    if m < 4:
        return kw in text
    need = max(1, int(m * thresh))
    for i in range(n - m + 1):
        same = 0
        for j in range(m):
            if text[i + j] == kw[j]:
                same += 1
                if same >= need:
                    break
        if same >= need:
            return True
    return False


def line_hit(norm_line: str, keywords, fz: float, exclude=()):
    """在一行归一化文本里找命中的关键词，返回关键词或 None。

    exclude 里的词只要出现在这一行，整行直接不算——判定只在这一个入口做，
    界面预览、监听轮询、离线校验走的都是它，不会出现「预览说不命中、实跑却发」。
    """
    for ex in exclude or ():
        e = normalize(ex)
        if e and e in norm_line:
            return None
    for kw in keywords:
        if kw.lower().startswith("re:"):
            try:
                if re.search(kw[3:], norm_line):
                    return kw
            except re.error:
                continue
            continue
        k = normalize(kw)
        if not k:
            continue
        if k in norm_line or (fz < 1.0 and fuzzy_contains(norm_line, k, fz)):
            return kw
    return None


INPUT_PLACEHOLDER_KEYS = (
    "使用技能", "引用对话", "今天帮你做些什么", "输入信息", "发送消息",
    "调用技能", "输入指令", "有什么可以帮", "问我任何",
)


def find_input_placeholder(rows, win_h):
    """找输入框占位符：位于窗口下部、含输入类提示语的文字行。

    rows 为 [(y0, x0, x1, y1, 文字)]（窗口内相对坐标）。
    返回 (x0, x1, y0, y1)；找不到返回 None。
    """
    cands = []
    for y0, x0, x1, y1, t in rows:
        if y0 < win_h * 0.6:
            continue
        flat = t.replace(" ", "").replace("“", "").replace("”", "")
        if any(k in flat for k in INPUT_PLACEHOLDER_KEYS) or (
                flat.startswith("输入") and len(flat) >= 4):
            cands.append((y0, x0, x1, y1, t))
    if not cands:
        return None
    # 取最靠下的一条：输入框在窗口底部，上方偶尔也会有同名提示语
    y0, x0, x1, y1, _t = max(cands, key=lambda r: r[0])
    return x0, x1, y0, y1


def derive_layout(rows, ww, wh):
    """由 OCR 行推算聊天监控区与输入框，全部用「窗口内相对坐标」。

    返回 {"roi": [x, y, w, h], "input": [x, y], "input_left": x}；找不到输入框返回 None。

    单独抽成纯函数，是因为这里的错（把相对横坐标当屏幕坐标用）只在窗口不贴屏幕
    左缘时才暴露，线上看不出来，必须能拿真实 OCR 行离线复算。
    """
    ph = find_input_placeholder(rows, wh)
    if not ph:
        return None
    px0, px1, py0, py1 = ph
    pyc = (py0 + py1) / 2

    # 输入框：占位符右侧那段空白一定落在框内
    in_x = min(px1 + 220.0, ww - 200.0)

    # 聊天列：纵向取占位符上方的内容，横向不越过窗口中线——右侧是推广栏，
    # 里面的「升级连续包月」之类文字不该算进监听区
    cap = min(px0 + ww * 0.5, ww - 40.0)
    col = [r for r in rows
           if (px0 - 280.0) < r[1] < cap
           and r[3] < py0 - 20.0
           and r[3] > wh * 0.04]

    left = max(0.0, px0 - 60.0)
    right = max([r[2] for r in col], default=px0 + 900.0) + 150.0
    right = max(px0 + 1000.0, min(right, cap))
    # 上边界不小于窗口高度的 10%：那一段是标题栏与聊天头部工具栏，
    # 靠 OCR 行去卡很容易把「智能体」「定时」这类按钮文字圈进来
    top = max(wh * 0.10, min([r[0] for r in col], default=wh * 0.12) - 120.0)
    bottom = py0 - 30.0

    return {
        "roi": [int(left), int(top), int(right - left), int(max(150.0, bottom - top))],
        "input": [int(in_x), int(pyc)],
        "input_left": int(left),
    }


# ---------------------------------------------------------------- OCR
class Ocr:
    """优先 RapidOCR，其次 Windows 系统 OCR；两者都必须可用其中一个。"""

    def __init__(self, log):
        self.log = log
        self.backend = None
        self._engine = None
        self._wrt = None
        self._lock = threading.Lock()

    def load(self, prefer: str = "auto"):
        """prefer: auto | rapidocr | winocr。auto 先试 RapidOCR（准但慢约 1-2s），
        其次系统 OCR（极快但漏字多，仅供轻量轮询使用）。"""
        if self.backend:
            return self.backend
        if prefer != "winocr":
            try:
                import numpy  # noqa: F401
                from rapidocr_onnxruntime import RapidOCR

                # 界面文字都是水平的，关掉角度分类器省掉一轮推理（约省 15%）
                self._engine = RapidOCR(use_angle_cls=False)
                self.backend = "RapidOCR"
                self.log("识别引擎：RapidOCR")
                return self.backend
            except Exception as e:
                if prefer == "rapidocr":
                    raise RuntimeError(f"RapidOCR 不可用：{e}")
                self.log(f"RapidOCR 不可用（{e.__class__.__name__}），改用系统 OCR")

        try:
            try:
                from winrt.windows.globalization import Language
                from winrt.windows.graphics.imaging import BitmapDecoder
                from winrt.windows.media.ocr import OcrEngine
                from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
            except ImportError:
                from winsdk.windows.globalization import Language
                from winsdk.windows.graphics.imaging import BitmapDecoder
                from winsdk.windows.media.ocr import OcrEngine
                from winsdk.windows.storage.streams import DataWriter, InMemoryRandomAccessStream

            eng = OcrEngine.try_create_from_language(Language("zh-Hans"))
            if eng is None:
                eng = OcrEngine.try_create_from_user_profile_languages()
            if eng is None:
                raise RuntimeError("系统未安装中文 OCR 语言包")
            self._wrt = (eng, BitmapDecoder, DataWriter, InMemoryRandomAccessStream)
            self.backend = "WindowsOCR"
            self.log(f"识别引擎：Windows 系统 OCR（{eng.recognizer_language.language_tag}）")
            return self.backend
        except Exception as e:
            raise RuntimeError(f"没有可用的 OCR 引擎：{e}")

    def run(self, img: Image.Image) -> str:
        with self._lock:
            if self.backend == "RapidOCR":
                import numpy as np

                res, _ = self._engine(np.asarray(img.convert("RGB")))
                if not res:
                    return ""
                return "\n".join(str(item[1]) for item in res)
            if self.backend == "WindowsOCR":
                return self._run_winocr(img)
            return ""

    def _run_winocr(self, img: Image.Image) -> str:
        import asyncio
        import io

        eng, BitmapDecoder, DataWriter, InMemoryRandomAccessStream = self._wrt

        async def go():
            buf = io.BytesIO()
            img.convert("RGB").save(buf, format="BMP")
            stream = InMemoryRandomAccessStream()
            writer = DataWriter(stream)
            writer.write_bytes(buf.getvalue())
            await writer.store_async()
            await writer.flush_async()
            stream.seek(0)
            decoder = await BitmapDecoder.create_async(stream)
            bitmap = await decoder.get_software_bitmap_async()
            out = await eng.recognize_async(bitmap)
            return "\n".join(line.text for line in out.lines)

        try:
            return asyncio.run(go())
        except Exception as e:
            self.log(f"系统 OCR 识别异常：{e}")
            return ""


# ---------------------------------------------------------------- 屏幕拾取
class Picker:
    """全屏半透明覆盖层：框选矩形 / 拾取单点。"""

    def __init__(self, root: tk.Tk, hint: str, mode: str):
        self.mode = mode
        self.result = None
        self.vx, self.vy, self.vw, self.vh = virtual_screen()

        root.withdraw()
        self.top = tk.Toplevel(root)
        self.top.overrideredirect(True)
        self.top.geometry(f"{self.vw}x{self.vh}+{self.vx}+{self.vy}")
        self.top.attributes("-topmost", True)
        self.top.attributes("-alpha", 0.28)
        self.top.configure(bg="black")

        self.canvas = tk.Canvas(self.top, bg="black", highlightthickness=0,
                                cursor="crosshair", width=self.vw, height=self.vh)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.create_text(self.vw // 2, 60, text=hint, fill="#ffffff",
                                font=("Microsoft YaHei UI", 20, "bold"))
        self.canvas.create_text(self.vw // 2, 100, text="Esc 取消", fill="#d0d0d0",
                                font=("Microsoft YaHei UI", 11))
        self.canvas.bind("<Button-1>", self.on_down)
        self.canvas.bind("<B1-Motion>", self.on_move)
        self.canvas.bind("<ButtonRelease-1>", self.on_up)
        self.top.bind("<Escape>", lambda e: self.cancel())
        self.top.focus_force()
        self._rect = None
        self._start = None
        self.top.wait_window(self.top)
        root.deiconify()

    def on_down(self, ev):
        self._start = (ev.x_root, ev.y_root)
        if self.mode == "rect":
            self._rect = self.canvas.create_rectangle(
                *self._start, *self._start, outline="#22c1ff", width=2)

    def on_move(self, ev):
        if self.mode == "rect" and self._rect:
            self.canvas.coords(self._rect, *self._start, ev.x_root, ev.y_root)

    def on_up(self, ev):
        x, y = ev.x_root, ev.y_root
        if self.mode == "point":
            self.result = (x, y)
        else:
            x0, y0 = self._start
            left, top = min(x0, x), min(y0, y)
            w, h = abs(x - x0), abs(y - y0)
            if w > 8 and h > 8:
                self.result = (left, top, w, h)
        self.top.destroy()

    def cancel(self):
        self.result = None
        self.top.destroy()


# ---------------------------------------------------------------- 主程序
class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = dict(DEFAULT_CFG)
        self.load_cfg()

        self.logq: queue.Queue[str] = queue.Queue()
        self.running = False
        self.worker = None
        self.ocr = Ocr(self.log)
        self.ocr_ready = False
        self.ocr_pref = None
        self.last_send_ts = 0.0
        self.last_hit = ""
        self.last_count = 0
        self.last_hit_count = 0
        self.baselined = False
        self.cleared = True
        self.last_ocr_text = ""
        self.win_hwnd = 0
        self.win_size_at_pick = None
        self.closing = False
        self._preview_win = None

        os.makedirs(LOG_DIR, exist_ok=True)
        self.build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(150, self.pump)
        self.log("就绪。顺序：框选监听区域 → 拾取输入框位置 → 开始。")

    # ---------------- 配置
    def load_cfg(self):
        if os.path.exists(CFG_PATH):
            try:
                with open(CFG_PATH, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                for k, v in saved.items():
                    if k in DEFAULT_CFG:
                        self.cfg[k] = v
            except Exception:
                pass

    def save_cfg(self):
        try:
            with open(CFG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.cfg, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.log(f"配置保存失败：{e}")

    # ---------------- 界面
    def build_ui(self):
        r = self.root
        r.title("AutoClaw 繁忙自动续跑")
        r.geometry("780x960")
        r.minsize(740, 760)
        f = ("Microsoft YaHei UI", 9)
        mono = ("Consolas", 9)
        try:
            ttk.Style().theme_use("vista")
        except Exception:
            pass

        head = tk.Frame(r, bg="#f2f3f5")
        head.pack(fill="x")
        self.status = tk.Label(head, text="未运行", bg="#f2f3f5", fg="#6b7280",
                               font=("Microsoft YaHei UI", 11, "bold"), anchor="w")
        self.status.pack(side="left", padx=12, pady=8)
        self.sub = tk.Label(head, text="", bg="#f2f3f5", fg="#6b7280",
                            font=f, anchor="e", justify="right")
        self.sub.pack(side="right", padx=12)

        body = ttk.Frame(r, padding=(12, 10, 12, 6))
        body.pack(fill="both", expand=True)

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="监听区域", font=f, width=9).pack(side="left")
        self.lbl_roi = ttk.Label(row, text="未设置", font=f, foreground="#b91c1c")
        self.lbl_roi.pack(side="left", padx=(0, 8))
        ttk.Button(row, text="自动定位", width=9, command=self.auto_locate).pack(side="left")
        ttk.Button(row, text="框选", width=7, command=self.pick_roi).pack(side="left", padx=4)
        ttk.Button(row, text="试识别", width=8, command=self.preview_roi).pack(side="left")

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="区域坐标", font=f, width=9).pack(side="left")
        self.v_roi = [tk.StringVar() for _ in range(4)]
        for i, name in enumerate(("x", "y", "宽", "高")):
            ttk.Entry(row, textvariable=self.v_roi[i], width=6).pack(side="left", padx=(0, 2))
            ttk.Label(row, text=name, font=f, foreground="#9ca3af").pack(side="left", padx=(0, 8))
        ttk.Button(row, text="应用", width=7, command=self.apply_roi_numbers).pack(side="left")

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(0, 6))
        ttk.Label(row, text="输入框位置", font=f, width=9).pack(side="left")
        self.lbl_input = ttk.Label(row, text="未设置", font=f, foreground="#b91c1c")
        self.lbl_input.pack(side="left", padx=(0, 8))
        ttk.Button(row, text="拾取", width=7, command=self.pick_input).pack(side="left")
        ttk.Label(row, text="   发送按钮", font=f).pack(side="left")
        self.lbl_send = ttk.Label(row, text="未设置", font=f)
        self.lbl_send.pack(side="left", padx=(0, 8))
        ttk.Button(row, text="拾取", width=7, command=self.pick_send).pack(side="left")

        ttk.Separator(body).pack(fill="x", pady=8)

        row = ttk.Frame(body)
        row.pack(fill="x")
        ttk.Label(row, text="轮询间隔", font=f).pack(side="left")
        self.v_interval = tk.StringVar(value=str(self.cfg["interval"]))
        ttk.Entry(row, textvariable=self.v_interval, width=5).pack(side="left", padx=(4, 12))
        ttk.Label(row, text="命中冷却", font=f).pack(side="left")
        self.v_cooldown = tk.StringVar(value=str(self.cfg["cooldown"]))
        ttk.Entry(row, textvariable=self.v_cooldown, width=5).pack(side="left", padx=(4, 12))
        ttk.Label(row, text="识别引擎", font=f).pack(side="left")
        self.v_engine = tk.StringVar(value=self.cfg["engine"])
        ttk.Combobox(row, textvariable=self.v_engine, width=10, state="readonly",
                     values=("auto", "rapidocr", "winocr")).pack(side="left", padx=4)

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="模糊阈值", font=f).pack(side="left")
        self.v_fuzzy = tk.StringVar(value=str(self.cfg["fuzzy"]))
        ttk.Entry(row, textvariable=self.v_fuzzy, width=5).pack(side="left", padx=(4, 12))
        self.v_bottom = tk.BooleanVar(value=self.cfg["bottom_only"])
        ttk.Checkbutton(row, text="只识别区域下部", variable=self.v_bottom).pack(side="left")
        self.v_ratio = tk.StringVar(value=str(int(float(self.cfg["bottom_ratio"]) * 100)))
        ttk.Entry(row, textvariable=self.v_ratio, width=4).pack(side="left", padx=(6, 2))
        ttk.Label(row, text="%", font=f).pack(side="left")
        ttk.Label(row, text="   默认全区域扫描", font=f,
                  foreground="#9ca3af").pack(side="left")

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="回复内容", font=f).pack(side="left")
        self.v_reply = tk.StringVar(value=str(self.cfg["reply_text"]))
        ttk.Entry(row, textvariable=self.v_reply, width=14).pack(side="left", padx=(4, 12))
        ttk.Label(row, text="发送方式", font=f).pack(side="left")
        self.v_sendby = tk.StringVar(value=self.cfg["send_by"])
        ttk.Combobox(row, textvariable=self.v_sendby, width=7, state="readonly",
                     values=("enter", "click")).pack(side="left", padx=4)
        ttk.Label(row, text="输入方式", font=f).pack(side="left", padx=(12, 0))
        self.v_typing = tk.StringVar(value=self.cfg["typing"])
        ttk.Combobox(row, textvariable=self.v_typing, width=9, state="readonly",
                     values=("clipboard", "unicode")).pack(side="left", padx=4)

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(8, 0))
        self.v_dry = tk.BooleanVar(value=self.cfg["dry_run"])
        ttk.Checkbutton(row, text="干跑模式（只记录，不发送）",
                        variable=self.v_dry).pack(side="left")
        self.v_restore = tk.BooleanVar(value=self.cfg["restore_clipboard"])
        ttk.Checkbutton(row, text="发送后还原剪贴板",
                        variable=self.v_restore).pack(side="left", padx=(12, 0))
        self.v_verify = tk.BooleanVar(value=self.cfg["verify_input"])
        ttk.Checkbutton(row, text="发送前回读校验",
                        variable=self.v_verify).pack(side="left", padx=(12, 0))

        row = ttk.Frame(body)
        row.pack(fill="x", pady=(8, 0))
        self.v_follow = tk.BooleanVar(value=self.cfg["follow_window"])
        ttk.Checkbutton(row, text="坐标跟随窗口", variable=self.v_follow,
                        command=self.on_follow_toggle).pack(side="left")
        self.lbl_win = ttk.Label(row, text=self.cfg["window_title"] or "未指定窗口",
                                 font=f, foreground="#6b7280")
        self.lbl_win.pack(side="left", padx=(8, 6))
        ttk.Button(row, text="选择窗口", width=9,
                   command=self.choose_window).pack(side="left")

        ttk.Separator(body).pack(fill="x", pady=8)

        kw = ttk.Frame(body)
        kw.pack(fill="x")
        kw.columnconfigure(0, weight=3)
        kw.columnconfigure(1, weight=2)

        kwl = ttk.Frame(kw)
        kwl.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ttk.Label(kwl, text="触发关键词（每行一条；前缀 re: 视为正则）", font=f).pack(anchor="w")
        self.txt_kw = tk.Text(kwl, height=5, font=mono)
        self.txt_kw.pack(fill="x", pady=(4, 0))
        self.txt_kw.insert("1.0", "\n".join(self.cfg["keywords"]))

        kwe = ttk.Frame(kw)
        kwe.grid(row=0, column=1, sticky="nsew")
        ttk.Label(kwe, text="排除词（含该词的行不算命中）", font=f).pack(anchor="w")
        self.txt_ex = tk.Text(kwe, height=5, font=mono)
        self.txt_ex.pack(fill="x", pady=(4, 0))
        self.txt_ex.insert("1.0", "\n".join(self.cfg.get("exclude") or DEFAULT_EXCLUDE))

        lg = ttk.Frame(body)
        lg.pack(fill="both", expand=True, pady=(8, 0))
        ttk.Label(lg, text="日志", font=f).pack(anchor="w")
        wrap = ttk.Frame(lg)
        wrap.pack(fill="both", expand=True)
        self.txt_log = tk.Text(wrap, height=9, font=mono, state="disabled",
                               bg="#fbfbfc", wrap="none")
        sb = ttk.Scrollbar(wrap, command=self.txt_log.yview)
        self.txt_log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.txt_log.pack(side="left", fill="both", expand=True)
        self.txt_log.tag_configure("hit", foreground="#c2410c")
        self.txt_log.tag_configure("send", foreground="#15803d")
        self.txt_log.tag_configure("err", foreground="#b91c1c")

        bar = tk.Frame(r, bg="#f2f3f5")
        bar.pack(fill="x")
        ttk.Button(bar, text="停止", width=10, command=self.stop).pack(side="left", padx=(12, 6), pady=8)
        ttk.Button(bar, text="清空日志", width=10, command=self.clear_log).pack(side="left", padx=6, pady=8)
        ttk.Button(bar, text="开始", width=14, command=self.start).pack(side="right", padx=(6, 12), pady=8)

        self.refresh_labels()

    def refresh_labels(self):
        def fmt_roi(v):
            return "未设置" if not v else f"{v[0]},{v[1]}  宽{v[2]} 高{v[3]}"

        def fmt_pt(v):
            return "未设置" if not v else f"{v[0]},{v[1]}"

        self.lbl_roi.configure(
            text=fmt_roi(self.cfg["roi"]),
            foreground="#111827" if self.cfg["roi"] else "#b91c1c")
        self.lbl_input.configure(
            text=fmt_pt(self.cfg["input_point"]),
            foreground="#111827" if self.cfg["input_point"] else "#b91c1c")
        self.lbl_send.configure(text=fmt_pt(self.cfg["send_point"]))
        roi = self.cfg["roi"]
        vals = [str(int(v)) for v in roi] if roi else ["", "", "", ""]
        for var, val in zip(self.v_roi, vals):
            var.set(val)

    def apply_roi_numbers(self):
        """按输入框里的数值精确设定区域，用于手工微调。"""
        try:
            v = [int(float(x.get())) for x in self.v_roi]
        except (ValueError, tk.TclError):
            messagebox.showwarning("提示", "四个坐标都要填整数")
            return
        if v[2] < 20 or v[3] < 20:
            messagebox.showwarning("提示", "宽和高至少要 20 像素")
            return
        self.cfg["roi"] = v
        if self.v_follow.get():
            self.update_rel()
        self.save_cfg()
        self.refresh_labels()
        self.log(f"监听区域：{v}")

    # ---------------- 日志
    def log(self, msg: str, tag: str = ""):
        self.logq.put(f"[{now_str()}] {msg}\t{tag}")

    def pump(self):
        if self.closing or not self.root.winfo_exists():
            return
        try:
            while True:
                line = self.logq.get_nowait()
                text, _, tag = line.partition("\t")
                self.txt_log.configure(state="normal")
                self.txt_log.insert("end", text + "\n", tag or ())
                self.txt_log.see("end")
                if int(self.txt_log.index("end-1c").split(".")[0]) > 900:
                    self.txt_log.delete("1.0", "300.0")
                self.txt_log.configure(state="disabled")
        except queue.Empty:
            pass
        except tk.TclError:
            return
        if self.running:
            self.sub.configure(text=f"最近识别：{self.last_ocr_text[:46]}")
        try:
            self.root.after(200, self.pump)
        except tk.TclError:
            pass

    def clear_log(self):
        self.txt_log.configure(state="normal")
        self.txt_log.delete("1.0", "end")
        self.txt_log.configure(state="disabled")

    def set_status(self, text: str, color: str):
        self.status.configure(text=text, fg=color)

    # ---------------- 窗口跟随
    def on_follow_toggle(self):
        if self.v_follow.get() and not (self.cfg.get("window_hwnd") or self.cfg.get("window_title")):
            self.log("坐标跟随已开启，但尚未选择窗口", "err")
        self.cfg["follow_window"] = bool(self.v_follow.get())
        self.save_cfg()

    def choose_window(self):
        wins = list_windows(exclude=(self.root.winfo_id(),))
        if not wins:
            messagebox.showinfo("提示", "没有找到可见窗口")
            return
        top = tk.Toplevel(self.root)
        top.title("选择目标窗口")
        top.geometry("620x400")
        top.transient(self.root)
        tk.Label(top, text="窗口标题会随对话名变化，程序按句柄锁定；应用重开后需重新选择",
                 font=("Microsoft YaHei UI", 9), fg="#6b7280").pack(anchor="w", padx=10, pady=(8, 0))
        lb = tk.Listbox(top, font=("Microsoft YaHei UI", 9))
        lb.pack(fill="both", expand=True, padx=10, pady=(6, 6))
        for hwnd, title, rect in wins:
            lb.insert("end", f"{title[:60]}    [{rect[2]}x{rect[3]}]")
        lb.selection_set(0)

        def ok():
            sel = lb.curselection()
            if sel:
                hwnd, title, rect = wins[sel[0]]
                self.cfg["window_hwnd"] = int(hwnd)
                self.cfg["window_title"] = title
                self.v_follow.set(True)
                self.cfg["follow_window"] = True
                self.lbl_win.configure(text=f"{title[:26]}  {rect[2]}x{rect[3]}")
                self.update_rel()
                self.save_cfg()
                self.log(f"目标窗口：{title}  @{rect[0]},{rect[1]}  {rect[2]}x{rect[3]}")
            top.destroy()

        b = tk.Frame(top)
        b.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(b, text="取消", width=10, command=top.destroy).pack(side="right", padx=(6, 0))
        ttk.Button(b, text="确定", width=10, command=ok).pack(side="right")

    def window_valid(self, hwnd):
        try:
            hwnd = int(hwnd or 0)
        except (TypeError, ValueError):
            return None
        if not hwnd or not u32.IsWindowVisible(hwnd):
            return None
        rect = window_rect(hwnd)
        if not rect or rect[2] < 200 or rect[3] < 150:
            return None
        return rect

    def find_target_window(self):
        """优先按窗口句柄（标题会随对话名变化，句柄更稳），失败再按标题关键字。"""
        rect = self.window_valid(self.cfg.get("window_hwnd"))
        if rect:
            return rect
        keys = [k.strip().lower() for k in (self.cfg.get("window_title") or "").split(",") if k.strip()]
        if not keys:
            return None
        fallback = None
        for hwnd, t, r in list_windows(exclude=(self.root.winfo_id(),)):
            tl = t.lower()
            if any(k == tl for k in keys):
                return r
            if fallback is None and any(k in tl for k in keys):
                fallback = r
        return fallback

    def update_rel(self):
        """按当前窗口位置换算相对比例，供窗口移动后复用。"""
        rect = self.find_target_window()
        if not rect:
            return
        wx, wy, ww, wh = rect
        self.win_size_at_pick = (ww, wh)

        def rel_roi(v):
            if not v:
                return None
            return [(v[0] - wx) / ww, (v[1] - wy) / wh, v[2] / ww, v[3] / wh]

        def rel_pt(v):
            if not v:
                return None
            return [(v[0] - wx) / ww, (v[1] - wy) / wh]

        self.cfg["roi_rel"] = rel_roi(self.cfg["roi"])
        self.cfg["input_rel"] = rel_pt(self.cfg["input_point"])
        self.cfg["send_rel"] = rel_pt(self.cfg["send_point"])

    def resolve(self) -> tuple:
        """返回运行时实际使用的 roi / input / send（跟随窗口时按比例重算）。"""
        roi, inp, snd = self.cfg["roi"], self.cfg["input_point"], self.cfg["send_point"]
        if not self.cfg.get("follow_window"):
            return roi, inp, snd
        rect = self.find_target_window()
        if not rect:
            return roi, inp, snd
        wx, wy, ww, wh = rect

        r = self.cfg.get("roi_rel")
        if r and roi:
            roi = [wx + r[0] * ww, wy + r[1] * wh, r[2] * ww, r[3] * wh]
        p = self.cfg.get("input_rel")
        if p and inp:
            inp = [wx + p[0] * ww, wy + p[1] * wh]
        s = self.cfg.get("send_rel")
        if s and snd:
            snd = [wx + s[0] * ww, wy + s[1] * wh]
        return roi, inp, snd

    # ---------------- 拾取
    def pick_roi(self):
        res = Picker(self.root, "拖动框选需要监听的聊天区域", "rect").result
        if res:
            self.cfg["roi"] = [int(v) for v in res]
            self.refresh_labels()
            if self.v_follow.get():
                self.update_rel()
            self.save_cfg()
            self.log(f"监听区域：{res}")
            self.preview_roi()   # 选完立刻验证，省得来回点

    def pick_input(self):
        res = Picker(self.root, "点击输入框内部", "point").result
        if res:
            self.cfg["input_point"] = [int(v) for v in res]
            self.refresh_labels()
            if self.v_follow.get():
                self.update_rel()
            self.save_cfg()
            self.log(f"输入框位置：{res}")

    def pick_send(self):
        res = Picker(self.root, "点击发送按钮", "point").result
        if res:
            self.cfg["send_point"] = [int(v) for v in res]
            self.refresh_labels()
            if self.v_follow.get():
                self.update_rel()
            self.save_cfg()
            self.log(f"发送按钮位置：{res}")

    def ensure_ocr(self):
        """按界面选择的引擎加载；切换引擎时重新初始化。"""
        pref = self.v_engine.get() if hasattr(self, "v_engine") else self.cfg["engine"]
        if self.ocr_ready and self.ocr_pref == pref:
            return
        self.ocr = Ocr(self.log)
        self.ocr_pref = pref
        self.ocr.load(pref)
        self.ocr_ready = True
        self.cfg["engine"] = pref

    def auto_locate(self):
        """按目标窗口的实际排版推算聊天区与输入框，省掉手动框选。

        依据：输入框占位符（形如「输入"@"使用技能」）定位输入框；
        聊天区 = 占位符左侧起、到消息文字右缘、纵向从内容上方到输入框上方。

        全程以「窗口内相对坐标」推算，最后一步才加上窗口原点换算成屏幕坐标。
        之前把 OCR 给出的相对横坐标直接当屏幕坐标用，只因窗口恰好贴屏幕左缘
        （wx≈0）才看着能用，窗口一挪位置区域就整体偏移。
        """
        rect = self.find_target_window()
        if not rect:
            if not messagebox.askyesno(
                    "提示", "还没锁定目标窗口。\n先点「选择窗口」锁定那个会报繁忙的窗口，再来自动定位。\n\n继续将用屏幕主区域试一次？"):
                return
            vx, vy, vw, vh = virtual_screen()
            rect = (vx, vy, vw, vh)
        try:
            self.ensure_ocr()
        except Exception as e:
            messagebox.showerror("提示", f"识别引擎不可用：{e}")
            return

        wx, wy, ww, wh = rect
        img = grab_region(wx, wy, ww, wh)
        if not img or img.width < 50:
            messagebox.showwarning("提示", "抓取窗口画面失败")
            return

        self.set_status("正在定位", "#b45309")
        self.root.update_idletasks()
        try:
            rows = self._ocr_lines(img)          # 窗口内相对坐标
        finally:
            self.set_status("未运行", "#6b7280")

        lay = derive_layout(rows, ww, wh)
        if not lay:
            messagebox.showwarning(
                "提示",
                "没找到输入框占位符文字。\n"
                "请确认目标窗口在最前、且窗口里能看到输入框提示语，然后重试；\n"
                "或改用「框选」手动指定区域。")
            return

        r = lay["roi"]
        roi = [int(wx + r[0]), int(wy + r[1]), r[2], r[3]]
        self.cfg["roi"] = roi
        self.cfg["input_point"] = [int(wx + lay["input"][0]), int(wy + lay["input"][1])]
        self.cfg["input_left"] = int(wx + lay["input_left"])

        if self.v_follow.get():
            self.update_rel()
        self.save_cfg()
        self.refresh_labels()
        self.log(f"自动定位：聊天区 {roi}（窗口内 {r[0]},{r[1]} {r[2]}x{r[3]}）")
        self.log(f"自动定位：输入框 @{self.cfg['input_point']}")
        self.preview_roi()

    def _ocr_lines(self, img):
        """返回 [(y0, x0, x1, y1, 文字)]，坐标为所传图片内的像素坐标。"""
        engine = self.ocr
        if engine.backend == "RapidOCR":
            import numpy as np

            with engine._lock:
                res, _ = engine._engine(np.asarray(img.convert("RGB")))
            rows = []
            for box, text, _score in res or []:
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]
                rows.append((min(ys), min(xs), max(xs), max(ys), str(text)))
        else:
            rows = []
            for i, line in enumerate(engine.run(img).splitlines()):
                rows.append((i * 20.0, 0.0, float(img.width), i * 20.0 + 20, line))
        rows.sort()
        return rows

    def _close_preview(self):
        """关掉上次的试识别窗口：它会盖在监听区域上，让下一次抓屏读到它自己。"""
        try:
            if self._preview_win is not None and self._preview_win.winfo_exists():
                self._preview_win.destroy()
        except tk.TclError:
            pass
        self._preview_win = None

    def preview_roi(self):
        roi = self.cfg["roi"]
        if not roi:
            messagebox.showinfo("提示", "请先框选监听区域")
            return
        self._close_preview()          # 先清场再抓屏
        self.root.update_idletasks()
        x, y, w, h = [int(v) for v in roi]
        img = grab_region(x, y, w, h)
        path = os.path.join(LOG_DIR, f"preview_{datetime.datetime.now():%H%M%S}.png")
        img.save(path)

        y_off = 0
        if self.v_bottom.get():
            try:
                ratio = min(1.0, max(0.1, float(self.v_ratio.get()) / 100))
            except (ValueError, tk.TclError):
                ratio = 0.45
            y_off = int(h * (1 - ratio))
        scan = img.crop((0, y_off, w, h))
        rows = []
        try:
            self.ensure_ocr()
            text = self.ocr.run(scan)
            if self.ocr.backend == "RapidOCR":
                rows = self._ocr_lines(scan)      # 画检测框用，坐标相对 scan
        except Exception as e:
            text = f"[识别失败] {e}"
        hit, count = ("", 0)
        if text and not text.startswith("["):
            hit, count = self.scan_hits(text, self.read_keywords(), self._ui_fuzzy())
        self.log(f"试识别完成：命中 {count} 处" + (f"，关键词「{hit}」" if hit else "（无）"),
                 "hit" if hit else "")
        if not hit:
            self.log("提示：看预览里的框——红框=命中，绿框=识别到但不匹配；"
                     "那行文字整个是空的说明没落进区域")
        view = self._annotate(scan, rows) if rows else scan
        self.show_result(view, text, hit, count, path, y_off, len(rows))

    def _annotate(self, img, rows):
        """在识别结果图上画出每行文字的检测框。

        这是判断「框选准不准」最直接的办法：区域要是没盖住那行提示，这里就没有
        对应的框；盖住了但关键词不对，就是绿框。红=命中，灰=被排除词挡掉，绿=已识别。
        """
        from PIL import ImageDraw

        out = img.convert("RGB").copy()
        draw = ImageDraw.Draw(out)
        kws, fz, ex = self.read_keywords(), self._ui_fuzzy(), self.read_exclude()
        for y0, x0, x1, y1, t in rows:
            norm = normalize(t)
            if line_hit(norm, kws, fz, ex):
                color = (220, 38, 38)
            elif line_hit(norm, kws, fz):
                color = (107, 114, 128)
            else:
                color = (22, 163, 74)
            draw.rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], outline=color, width=2)
        return out

    def show_result(self, view, text, hit, count, path, y_off, nrows):
        from PIL import ImageTk

        win = tk.Toplevel(self.root)
        win.title("试识别结果")
        # 放在监听区域之外，否则它自己会被下一次抓屏读进去
        vx, vy, vw, vh = virtual_screen()
        pw, ph = 960, 760
        roi = self.cfg.get("roi")
        rx = roi[0] if roi else vx + vw
        if rx >= vx + pw + 20:
            px, py = vx + 20, vy + 40
        elif (roi[0] + roi[2] if roi else 0) <= vx + vw - pw - 20:
            px, py = vx + vw - pw - 20, vy + 40
        else:
            px, py = vx + 20, vy + 40
        win.geometry(f"{pw}x{ph}+{px}+{py}")
        win.lift()
        self._preview_win = win

        info = tk.Label(
            win, font=("Microsoft YaHei UI", 9), anchor="w", justify="left",
            fg="#15803d" if hit else "#b91c1c",
            text=(f"命中 {count} 处 · 关键词「{hit}」" if hit
                  else f"未命中（区域内识别到 {nrows} 行文字）")
                 + f"    引擎：{self.ocr.backend or '未加载'}"
                 + f"    识别范围：y+{y_off} 以下 {view.width}x{view.height}"
                 + f"    截图：{os.path.basename(path)}")
        info.pack(fill="x", padx=10, pady=(8, 2))
        tk.Label(win, font=("Microsoft YaHei UI", 8), anchor="w", fg="#6b7280",
                 text="红框 = 命中关键词；灰框 = 命中但被排除词挡掉；绿框 = 已识别未命中。"
                      "那行繁忙提示应当有框，且应是红框。"
                 ).pack(fill="x", padx=10, pady=(0, 4))

        box = ttk.Frame(win)
        box.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        box.rowconfigure(0, weight=3)
        box.rowconfigure(1, weight=2)
        box.columnconfigure(0, weight=1)

        maxw = 940
        scale = min(1.0, maxw / max(1, view.width))
        show = (view.resize((int(view.width * scale), int(view.height * scale)))
                if scale < 1 else view)
        tkimg = ImageTk.PhotoImage(show)
        lab = tk.Label(box, image=tkimg, bg="#222")
        lab.image = tkimg
        lab.grid(row=0, column=0, sticky="nsew")

        t = tk.Text(box, font=("Consolas", 9), wrap="word")
        t.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        t.insert("1.0", text or "（未识别到文字）")
        t.insert("end", "\n\n---- 归一化后 ----\n" + normalize(text or ""))
        t.configure(state="disabled")

    # ---------------- 匹配
    def read_keywords(self) -> list:
        raw = self.txt_kw.get("1.0", "end").strip()
        return [ln.strip() for ln in raw.splitlines() if ln.strip()] or list(DEFAULT_KEYWORDS)

    def read_exclude(self) -> list:
        try:
            raw = self.txt_ex.get("1.0", "end").strip()
        except (AttributeError, tk.TclError):
            return list(DEFAULT_EXCLUDE)
        return [ln.strip() for ln in raw.splitlines() if ln.strip()]

    @staticmethod
    def _line_hits(norm_line: str, keywords: list, fz: float):
        return line_hit(norm_line, keywords, fz)

    def scan_hits(self, text: str, keywords=None, fz: float = 0.85, exclude=None):
        """逐行匹配，返回 (关键词, 命中行数)。

        用「命中行数」而不是「是否有命中」，是因为历史记录会不断堆积同类提示：
        数量增加说明又出现了一条新提示，可以据此判断是否该再发一次。
        逐行匹配也避免了跨行拼接造成的误判。
        """
        if not text:
            return "", 0
        kws = list(keywords) if keywords is not None else self.read_keywords()
        ex = list(exclude) if exclude is not None else self.read_exclude()
        best = ""
        count = 0
        for line in text.splitlines():
            norm = normalize(line)
            if not norm:
                continue
            kw = line_hit(norm, kws, fz, ex)
            if kw:
                if not best:
                    best = kw
                count += 1
        return best, count

    def match(self, text: str) -> str:
        """仅用于界面预览：返回命中的关键词。"""
        kw, _ = self.scan_hits(text, self.read_keywords(), self._ui_fuzzy())
        return kw

    def _ui_fuzzy(self) -> float:
        try:
            return min(1.0, max(0.5, float(self.v_fuzzy.get())))
        except (ValueError, tk.TclError):
            return float(self.cfg.get("fuzzy", 0.85))

    # ---------------- 运行控制
    def collect_cfg(self):
        self.cfg["keywords"] = self.read_keywords()
        self.cfg["exclude"] = self.read_exclude()
        self.cfg["interval"] = max(0.5, float(self.v_interval.get() or 2))
        self.cfg["cooldown"] = max(3.0, float(self.v_cooldown.get() or 25))
        try:
            self.cfg["fuzzy"] = min(1.0, max(0.5, float(self.v_fuzzy.get())))
        except ValueError:
            self.cfg["fuzzy"] = 0.85
        self.cfg["engine"] = self.v_engine.get() or "auto"
        self.cfg["bottom_only"] = bool(self.v_bottom.get())
        self.cfg["bottom_ratio"] = min(1.0, max(0.1, float(self.v_ratio.get() or 45) / 100))
        self.cfg["reply_text"] = self.v_reply.get() or "继续"
        self.cfg["send_by"] = self.v_sendby.get()
        self.cfg["typing"] = self.v_typing.get()
        self.cfg["dry_run"] = bool(self.v_dry.get())
        self.cfg["restore_clipboard"] = bool(self.v_restore.get())
        self.cfg["verify_input"] = bool(self.v_verify.get())
        self.cfg["follow_window"] = bool(self.v_follow.get())
        if self.cfg["follow_window"]:
            self.update_rel()
        self.save_cfg()

    def start(self):
        if self.running:
            return
        if not self.cfg["roi"]:
            messagebox.showwarning("提示", "请先框选监听区域")
            return
        if not self.v_dry.get() and not self.cfg["input_point"]:
            messagebox.showwarning("提示", "请先拾取输入框位置，或勾选干跑模式")
            return
        if self.v_sendby.get() == "click" and not self.cfg.get("send_point"):
            messagebox.showwarning("提示", "发送方式为点击时必须先拾取发送按钮")
            return
        self.collect_cfg()
        self._close_preview()   # 结果窗口留着会挡住监听区域，开跑前先收掉

        if self.cfg["follow_window"]:
            rect = self.find_target_window()
            if rect:
                self.log(f"锁定目标窗口 @{rect[0]},{rect[1]}  {rect[2]}x{rect[3]}")
            else:
                self.log("未找到目标窗口，改用已保存的固定坐标", "err")

        self.running = True
        self.last_send_ts = 0.0
        self.last_count = 0
        self.baselined = False
        self.cleared = True
        self.set_status("运行中", "#15803d")
        self.worker = threading.Thread(target=self.loop, daemon=True)
        self.worker.start()

    def stop(self):
        if not self.running:
            return
        self.running = False
        self.set_status("未运行", "#6b7280")
        self.sub.configure(text="")
        self.log("已停止")

    def on_close(self):
        self.closing = True
        self.running = False
        self.collect_cfg()
        self.root.after(150, self.root.destroy)

    # ---------------- 主循环
    def loop(self):
        try:
            self.ensure_ocr()
        except Exception as e:
            self.log(f"识别引擎加载失败：{e}", "err")
            self.running = False
            self.set_status("识别引擎不可用", "#b91c1c")
            return

        while self.running:
            t0 = time.time()
            try:
                self.tick()
            except Exception:
                self.log("轮询异常：" + traceback.format_exc(limit=2).replace("\n", " | "), "err")
            time.sleep(max(0.2, self.cfg["interval"] - (time.time() - t0)))

    def tick(self):
        roi, _, _ = self.resolve()
        if not roi:
            return
        x, y, w, h = [int(v) for v in roi]
        y_off = 0
        if self.cfg["bottom_only"]:
            y_off = int(h * (1 - self.cfg["bottom_ratio"]))
            h2 = h - y_off
        else:
            h2 = h
        img = grab_region(x, y + y_off, w, h2)
        if not img or img.width < 5 or img.height < 5:
            return
        text = self.ocr.run(img)
        self.last_ocr_text = " ".join(text.split())
        hit, count = self.scan_hits(text, self.cfg["keywords"], self.cfg["fuzzy"],
                                    self.cfg.get("exclude") or list(DEFAULT_EXCLUDE))
        self.last_hit_count = count

        if count == 0:
            # 提示从画面里消失过，说明界面已经推进，允许下一次立即发送
            self.cleared = True
            return

        now = time.time()
        if not self.baselined:
            # 首次扫描只记录基线：启动前历史里已有的旧提示不触发发送，
            # 冷却也从这一刻开始算，避免一启动就发。
            self.baselined = True
            self.last_count = count
            self.cleared = False
            self.last_send_ts = now
            self.log(f"基线：区域内已有 {count} 处提示，仅在新提示出现时发送")
            return

        since = now - self.last_send_ts
        if since < self.cfg["cooldown"]:
            return
        # 数量没增加、界面也没变化过，说明还是同一处旧提示：先等，最多等 3 倍冷却兜底
        if (not self.cleared) and count <= self.last_count and since < self.cfg["cooldown"] * 3:
            return

        stamp = datetime.datetime.now()
        try:
            shot = os.path.join(LOG_DIR, f"hit_{stamp:%Y%m%d_%H%M%S}.png")
            grab_region(x, y, w, h).save(shot)
            tail = f"，存证 {os.path.basename(shot)}"
        except Exception:
            tail = ""
        self.log(f"命中「{hit}」第 {count} 处{tail}", "hit")

        if self.cfg["dry_run"]:
            self.log("干跑模式，未发送")
            self.last_send_ts = now
            self.last_count = count
            self.cleared = False
            return

        try:
            self.do_send()
        except Exception as e:
            self.log(f"发送失败：{e}", "err")
            self.last_send_ts = now
            return
        self.last_send_ts = time.time()
        self.last_count = count
        self.cleared = False
        self.log(f"已发送「{self.cfg['reply_text']}」", "send")

    def _write_and_verify(self, reply: str) -> bool:
        """点输入框 -> 粘两次探针 -> 回读剪贴板确认真落进去了 -> 换成回复文本。

        为什么要粘「两次」：单次粘探针再 Ctrl+A/Ctrl+C 回读是证明不了任何事情的。
        输入框空着的时候 Ctrl+C 本来就什么也不复制，剪贴板会保留上一次写入的值——
        于是「没粘进去」和「粘进去了」读出来一模一样，白高兴一场（实测踩过）。

        所以连粘两次再去复制：真落进可编辑框，内容会变成两份探针；
        没落进去则粘贴全是空操作，剪贴板始终只有一份。两者不可能混淆。

        返回 True 表示输入框里已是待发送内容且处于选中态，可以按回车。
        """
        px, py0 = [int(v) for v in self.cfg["input_point"]]
        marker = "wbprobe%d" % random.randint(1000000, 9999999)
        doubled = marker * 2

        for dy in (0, -24, 24, -48, 48):
            click_at(px, py0 + dy)
            time.sleep(0.25)
            ctrl_key(VK_A)              # 框内旧内容随第一次粘贴一并替换
            time.sleep(0.06)
            if not set_clipboard_text(marker):
                type_unicode(marker)
            else:
                time.sleep(0.05)
                ctrl_key(VK_V)
            time.sleep(0.18)
            tap_key(VK_END)             # 收起选区、光标落到末尾，第二次粘贴才是追加
            time.sleep(0.05)
            if not set_clipboard_text(marker):
                type_unicode(marker)
            else:
                time.sleep(0.05)
                ctrl_key(VK_V)
            time.sleep(0.18)
            ctrl_key(VK_A)
            time.sleep(0.06)
            ctrl_key(VK_C)
            time.sleep(0.12)

            got = (get_clipboard_text() or "").strip()
            if got == doubled:
                if dy:
                    self.cfg["input_point"] = [px, py0 + dy]
                    self.log(f"输入框位置已自动修正 {dy:+d}px")
                # 此刻框内是两份探针且全选中，直接整段替换成要发的文本
                if not set_clipboard_text(reply):
                    self.log("写剪贴板失败，改用直接键入")
                    ctrl_key(VK_A)
                    time.sleep(0.05)
                    type_unicode(reply)
                else:
                    time.sleep(0.05)
                    ctrl_key(VK_V)
                time.sleep(0.15)
                return True

            self.log(f"落点未确认（偏移 {dy:+d}）回读到「{got[:20]}」"
                     + ("，重试" if dy != 48 else "，放弃"))
        return False

    def do_send(self):
        _, inp, snd = self.resolve()
        reply = self.cfg["reply_text"]
        backup = ""
        if self.cfg["typing"] == "clipboard" and self.cfg["restore_clipboard"]:
            backup = get_clipboard_text()

        if self.cfg.get("verify_input", True):
            if not self._write_and_verify(reply):
                raise RuntimeError("点了输入框仍确认不到落点，已放弃发送（避免误发到别处）")
        else:
            px, py = [int(v) for v in inp]
            click_at(px, py)
            time.sleep(0.18)
            ctrl_key(VK_A)
            time.sleep(0.08)
            if self.cfg["typing"] == "clipboard":
                if set_clipboard_text(reply):
                    time.sleep(0.06)
                    ctrl_key(VK_V)
                else:
                    self.log("写剪贴板失败，改用直接键入")
                    type_unicode(reply)
            else:
                type_unicode(reply)
            time.sleep(0.18)

        if self.cfg["send_by"] == "click" and snd:
            click_at(int(snd[0]), int(snd[1]))
        else:
            tap_key(VK_RETURN)

        if backup and self.cfg["typing"] == "clipboard":
            time.sleep(0.8)
            set_clipboard_text(backup)


def install_crash_guard():
    """把未捕获异常写到 logs/crash.log，避免 pythonw 启动时静默退出。"""
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, "crash.log")

    def hook(exc_type, exc, tb):
        import traceback as _tb

        text = "".join(_tb.format_exception(exc_type, exc, tb))
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"\n===== {now_str()} =====\n{text}")
        except Exception:
            pass
        try:
            ctypes.windll.user32.MessageBoxW(None, text[-1200:], "AutoClaw 繁忙自动续跑 · 异常", 0x10)
        except Exception:
            pass

    sys.excepthook = hook
    try:
        threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)
    except Exception:
        pass


def hide_console():
    """用 python.exe 启动时隐藏控制台窗口；pythonw 下无控制台，忽略。
    设 BUSY_WATCH_KEEP_CONSOLE=1 可保留控制台便于看报错。"""
    if os.environ.get("BUSY_WATCH_KEEP_CONSOLE") == "1":
        return
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)
    except Exception:
        pass


def main():
    install_crash_guard()
    hide_console()
    root = tk.Tk()
    App(root)
    # 目标应用常常是全屏最大化窗口，新窗口可能被压在下面；短暂置顶确保可见
    root.lift()
    root.attributes("-topmost", True)
    root.focus_force()
    root.after(800, lambda: root.attributes("-topmost", False))
    root.mainloop()


if __name__ == "__main__":
    main()
