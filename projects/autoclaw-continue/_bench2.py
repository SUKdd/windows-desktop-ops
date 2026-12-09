# -*- coding: utf-8 -*-
import time, numpy as np
from PIL import Image
from rapidocr_onnxruntime import RapidOCR

img = Image.open("logs/_roi_check.png").convert("RGB")
arr = np.asarray(img)
print("尺寸", img.size)

cfgs = {
    "默认": {},
    "关角度分类": {"use_angle_cls": False},
    "关角度+max1600": {"use_angle_cls": False, "limit_type": "max", "limit_side_len": 1600},
    "关角度+max1280": {"use_angle_cls": False, "limit_type": "max", "limit_side_len": 1280},
}
for name, kw in cfgs.items():
    try:
        eng = RapidOCR(**kw)
        ts = []
        n = 0
        for i in range(3):
            t0 = time.time()
            res, _ = eng(arr)
            ts.append(time.time() - t0)
            n = len(res or [])
        print(f"{name:16s} {['%.2f' % t for t in ts]}  {n} 行")
    except Exception as e:
        print(f"{name:16s} 失败 {type(e).__name__}: {e}")
