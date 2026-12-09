# -*- coding: utf-8 -*-
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw
from PIL import Image

SAMPLE = r"C:/Users/SKDD.I5-14600KF-SKDD/.workbuddy/clipboard-images/clipboard-2026-09-21T12-00-36-025Z-e46d50bc.png"
print("样例存在:", os.path.exists(SAMPLE))
if not os.path.exists(SAMPLE):
    raise SystemExit
src = Image.open(SAMPLE)
print("尺寸", src.size)
busy = src.crop((620, 412, 2010, 478))
busy.save("logs/_dbg_busy.png")
ocr = bw.Ocr(print)
ocr.load("rapidocr")
t = ocr.run(busy)
print("裁剪OCR结果 =", repr(t))
print("归一化 =", repr(bw.normalize(t)))
print("无排除命中 =", bw.line_hit(bw.normalize(t), list(bw.DEFAULT_KEYWORDS), 0.85))
print("带排除命中 =", bw.line_hit(bw.normalize(t), list(bw.DEFAULT_KEYWORDS), 0.85, list(bw.DEFAULT_EXCLUDE)))
