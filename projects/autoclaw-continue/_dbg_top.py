# -*- coding: utf-8 -*-
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw
from PIL import Image
from rapidocr_onnxruntime import RapidOCR
shot = Image.open("fixtures/window_busy.png").convert("RGB")
res, _ = RapidOCR(use_angle_cls=False)(np.asarray(shot))
rows = []
for box, t, _s in res or []:
    xs=[p[0] for p in box]; ys=[p[1] for p in box]
    rows.append((min(ys), min(xs), max(xs), max(ys), str(t)))
rows.sort()
print("y<400 的行（x0=1051 起、宽 3864 的窗口）：")
for r in rows:
    if r[0] < 400:
        print(f"  y={r[0]:5.0f}-{r[3]:5.0f} x={r[1]:5.0f}-{r[2]:5.0f}  {r[4][:44]}")
