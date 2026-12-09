# -*- coding: utf-8 -*-
"""重新定位并按真实窗口校验监听区，同时把结果写回 config.json。

做的事：
  1. 把目标窗口提到最前，整窗 OCR 拿到所有文字行的真实坐标；
  2. 用 derive_layout() 复算监听区与输入框（纯函数，与界面里「自动定位」同一套逻辑）；
  3. 检查已有繁忙提示是否落在监听区内、关键词是否命中，并输出标注图；
  4. 顺带测一轮监听区 OCR 耗时，确认轮询间隔够用；
  5. 把算出的坐标与相对比例写回 config.json（bottom_only 一并关掉）。

运行：  "…\\envs\\guiwx\\Scripts\\python.exe" recalibrate.py [窗口标题关键字]
默认关键字 AutoClaw。第一次跑建议先切到目标窗口，脚本会把它抢到最前。
"""

import ctypes
import json
import os
import sys
import time

import numpy as np
from PIL import ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw

u32 = ctypes.WinDLL("user32", use_last_error=True)
u32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
u32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
u32.BringWindowToTop.argtypes = [ctypes.c_void_p]

KEY = sys.argv[1] if len(sys.argv) > 1 else "AutoClaw"

cands = [w for w in bw.list_windows(60)
         if KEY.lower() in w[1].lower() and w[2][2] * w[2][3] > 1_000_000]
if not cands:
    raise SystemExit(f"没找到标题含「{KEY}」的大窗口，先把它打开再跑")
print("候选窗口：")
for h, t, r in cands:
    print(f"  pid={bw.window_pid(h):6d} {r[2]}x{r[3]} @{r[0]},{r[1]}  {t[:56]}")

hwnd, title, _rect = cands[0]
u32.ShowWindow(hwnd, 9)
u32.BringWindowToTop(hwnd)
u32.SetForegroundWindow(hwnd)
time.sleep(1.2)

wx, wy, ww, wh = bw.window_rect(hwnd)
print(f"\n窗口：{title[:50]}  {ww}x{wh} @{wx},{wy}")
img = bw.grab_region(wx, wy, ww, wh)

ocr = bw.Ocr(lambda m: print("   ", m))
if ocr.load("rapidocr") != "RapidOCR":
    raise SystemExit("RapidOCR 不可用")

t0 = time.time()
res, _ = ocr._engine(np.asarray(img.convert("RGB")))
rows = []
for box, text, _score in res or []:
    xs = [p[0] for p in box]
    ys = [p[1] for p in box]
    rows.append((min(ys), min(xs), max(xs), max(ys), str(text)))
rows.sort()
print(f"\n整窗 OCR {time.time() - t0:.2f}s，{len(rows)} 行")

lay = bw.derive_layout(rows, ww, wh)
if not lay:
    raise SystemExit("定位失败：整窗里没找到输入框占位符文字")

rx, ry, rw, rh = lay["roi"]
print(f"窗口内定位：监听区 {lay['roi']}   输入框 {lay['input']}")
print(f"窗口内比例：监听区 x={rx / ww:.4f} y={ry / wh:.4f} "
      f"w={rw / ww:.4f} h={rh / wh:.4f}")

kws = list(bw.DEFAULT_KEYWORDS)
ex = list(bw.DEFAULT_EXCLUDE)

inside = [r for r in rows
          if r[1] >= rx - 5 and r[2] <= rx + rw + 5
          and r[0] >= ry - 5 and r[3] <= ry + rh + 5]
hits = []
blocked = []
for y0, x0, x1, y1, t in inside:
    norm = bw.normalize(t)
    kw = bw.line_hit(norm, kws, 0.85, ex)
    if kw:
        hits.append((int(y0), int(x0), int(x1), int(y1), kw, t))
    else:
        bare = bw.line_hit(norm, kws, 0.85)
        if bare:
            blocked.append((int(y0), bare, t))

print(f"\n监听区内 {len(inside)} 行 / 命中 {len(hits)} 行"
      + (f" / 被排除词挡掉 {len(blocked)} 行" if blocked else ""))
for y0, x0, x1, y1, kw, t in hits:
    print(f"  命中「{kw}」 y={y0}-{y1} x={x0}-{x1}  {t[:52]}")
for y0, bare, t in blocked:
    print(f"  排除「{bare}」 y={y0}  {t[:52]}")
if not hits:
    print("  当前没有繁忙提示（也可能刚好没报）——看标注图里的绿框确认区域盖住了对话文字")

crop = img.crop((rx, ry, rx + rw, ry + rh))
t0 = time.time()
text = ocr.run(crop)
print(f"\n监听区 OCR 单轮 {time.time() - t0:.2f}s，"
      f"{len([l for l in text.splitlines() if l.strip()])} 行文字")


class _K:
    read_keywords = staticmethod(lambda: kws)
    read_exclude = staticmethod(lambda: list(bw.DEFAULT_EXCLUDE))
    _ui_fuzzy = staticmethod(lambda: 0.85)


kw, cnt = bw.App.scan_hits(_K(), text)
print(f"scan_hits 结果：关键词「{kw or '无'}」 命中 {cnt} 处")

out = crop.convert("RGB").copy()
d = ImageDraw.Draw(out)
for y0, x0, x1, y1, t in inside:
    norm = bw.normalize(t)
    if bw.line_hit(norm, kws, 0.85, ex):
        color = (220, 38, 38)          # 命中
    elif bw.line_hit(norm, kws, 0.85):
        color = (107, 114, 128)        # 命中但被排除词挡掉
    else:
        color = (22, 163, 74)          # 已识别未命中
    d.rectangle([x0 - rx - 3, y0 - ry - 3, x1 - rx + 3, y1 - ry + 3],
                outline=color, width=3)
os.makedirs(bw.LOG_DIR, exist_ok=True)
path = os.path.join(bw.LOG_DIR, "_roi_check.png")
out.save(path)
print(f"标注图：{path}")

cfg = bw.DEFAULT_CFG.copy()
if os.path.exists(bw.CFG_PATH):
    with open(bw.CFG_PATH, "r", encoding="utf-8") as f:
        cfg.update(json.load(f))
cfg["roi"] = [int(wx + rx), int(wy + ry), int(rw), int(rh)]
cfg["input_point"] = [int(wx + lay["input"][0]), int(wy + lay["input"][1])]
cfg["input_left"] = int(wx + lay["input_left"])
cfg["roi_rel"] = [rx / ww, ry / wh, rw / ww, rh / wh]
cfg["input_rel"] = [lay["input"][0] / ww, lay["input"][1] / wh]
cfg["bottom_only"] = False
cfg["window_hwnd"] = int(hwnd)
cfg["window_title"] = title
with open(bw.CFG_PATH, "w", encoding="utf-8") as f:
    json.dump(cfg, f, ensure_ascii=False, indent=2)
print(f"已写回 config.json：监听区 {cfg['roi']}  输入框 {cfg['input_point']}  bottom_only=False")
