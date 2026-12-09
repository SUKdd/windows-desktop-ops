# -*- coding: utf-8 -*-
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import busy_watch as bw
from PIL import Image

print("cpu count =", os.cpu_count())
img = Image.open("logs/_roi_check.png")
print("基准图", img.size)

from rapidocr_onnxruntime import RapidOCR
eng = RapidOCR()
arr = np.asarray(img.convert("RGB"))
for tag, a in (("全图", arr), ("半尺寸", np.asarray(img.resize((img.width//2, img.height//2)))),):
    for i in range(2):
        t0 = time.time()
        res, _ = eng(a)
        print(f"{tag} 第{i+1}次 {time.time()-t0:.2f}s  {len(res or [])} 行")

small = arr[:200, :600]
t0 = time.time(); eng(small); print(f"小图 600x200 {time.time()-t0:.2f}s")

t0 = time.time(); eng(arr); print(f"再来一次全图 {time.time()-t0:.2f}s")
import rapidocr_onnxruntime as r
print("版本", getattr(r, "__version__", "?"))
