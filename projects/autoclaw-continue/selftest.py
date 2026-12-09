# -*- coding: utf-8 -*-
"""自检脚本：验证归一化、模糊匹配、裁剪判定与发送状态机。

运行：  "…\\envs\\guiwx\\Scripts\\python.exe" selftest.py

其中「裁剪判定」需要一张 AutoClaw 出现繁忙提示的截图；截图不存在时自动跳过。
把截图路径改成本机任意一张同类截图即可。
"""

import os

from PIL import Image

import busy_watch as bw

SAMPLE = r"C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy\clipboard-images\clipboard-2026-09-21T12-00-36-025Z-e46d50bc.png"

PASS = True


def report(name, got, want):
    global PASS
    ok = got == want
    PASS = PASS and ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: got={got!r} want={want!r}")


class KeyStub:
    """复用真实的匹配实现，只提供它需要的依赖。"""

    scan_hits = bw.App.scan_hits
    match = bw.App.match

    def __init__(self, fz=0.85):
        self._fz = fz

    def read_keywords(self):
        return list(bw.DEFAULT_KEYWORDS)

    def read_exclude(self):
        return list(bw.DEFAULT_EXCLUDE)

    def _ui_fuzzy(self):
        return self._fz


# ---------------------------------------------------------------- 纯逻辑
print("== 归一化 ==")
report("去掉汉字间空格", bw.normalize("系 统 繁 忙"), "系统繁忙")
report("全角标点", bw.normalize("系统繁忙：请稍后"), "系统繁忙:请稍后")
report("换行制表符", bw.normalize("系统\r\n\t繁忙"), "系统繁忙")

print("\n== 模糊匹配（4 字词，阈值 0.85 -> 需命中 3 字）==")
report("完全一致", bw.fuzzy_contains("系统繁忙", "系统繁忙", 0.85), True)
report("错一字", bw.fuzzy_contains("系统繁化，请稍后重试", "系统繁忙", 0.85), True)
report("错两字", bw.fuzzy_contains("系X繁X，请稍后", "系统繁忙", 0.85), False)
report("短词只做精确匹配", bw.fuzzy_contains("系统繁忙", "忙X", 0.85), False)
report("无关文案", bw.fuzzy_contains("已拷到桌面再抽查中间章节", "系统繁忙", 0.85), False)

print("\n== 关键词判定（真实 App.scan_hits）==")
stub = KeyStub()
report("标准繁忙文案", stub.scan_hits("当前使用人数较多，系统繁忙，请稍后重试")[1], 1)
report("OCR 插空格的文案", stub.scan_hits("当 前 使 用 人 数 较 多 ， 系 统 繁 忙")[1], 1)
report("OCR 误识一字的文案", stub.scan_hits("系统繁化，请稍后重试")[1], 1)
report("普通文案", stub.scan_hits("已拷到桌面。再抽查中间章节，确认全程渲染正常：")[1], 0)
report("同一条出现两次", stub.scan_hits("系统繁忙，请稍后重试\n别的\n系统繁忙，请稍后重试")[1], 2)
report("四行里两行命中", stub.scan_hits("第一行正常\n系统繁忙\n第三行也正常\n稍后重试一下")[1], 2)
report("命中关键词名", stub.scan_hits("系统繁忙，请稍后重试")[0], "系统繁忙")

print("\n== 排除词（繁忙提示旁的会员推广卡片）==")
# 真实的繁忙提示自己就带「或升级为连续包月会员，享优先处理权益」，
# 排除词一旦写成这类字样，真命中会被一起排掉——这条就是防这个回归的。
REAL_BUSY = "当前使用人数较多，系统繁忙，请稍后重试，或升级为连续包月会员，享优先处理权益"
PROMO = "升级连续包月会员，无需排队享高峰优先处理，超值套餐每月5000"
MIXED = REAL_BUSY + "\n" + PROMO
report("带推广词的真繁忙提示仍命中", stub.scan_hits(REAL_BUSY)[1], 1)
report("推广卡片不命中", stub.scan_hits(PROMO)[1], 0)
report("两行混排只算 1 处", stub.scan_hits(MIXED)[1], 1)
report("命中入口本身也受排除词约束",
       bw.line_hit(bw.normalize(PROMO), list(bw.DEFAULT_KEYWORDS), 0.85,
                   list(bw.DEFAULT_EXCLUDE)),
       None)
report("「排队」已从默认关键词移除",
       bw.line_hit(bw.normalize(PROMO), list(bw.DEFAULT_KEYWORDS), 0.85), None)

# ---------------------------------------------------------------- 区域推算
print("\n== 区域推算（真实窗口 3864x2100 的 OCR 行）==")
# 坐标取自线上实测：繁忙提示在聊天区中部，输入框占位符在底部，
# 右上是右侧推广栏，左上角是侧边栏文字——后两者都不该进监听区。
ROWS = [
    (499, 118, 231, 523, "AutoClaw"),                       # 左侧栏
    (673, 1092, 2021, 696, "当前使用人数较多，系统繁忙，请稍后重试"),   # 目标行
    (808, 1453, 2182, 831, "升级连续包月会员，无需排队享高峰优先处理"),
    (1337, 1112, 1351, 1360, "已编辑2个文件"),
    (1884, 1051, 1288, 1916, '输入"@"使用技能'),                # 输入框占位符
    (1979, 3347, 3519, 2005, "不要再模仿我了"),                # 右侧推广栏
]
lay = bw.derive_layout(ROWS, 3864, 2100)
if lay is None:
    report("能定位到输入框", False, True)
else:
    report("能定位到输入框", True, True)
    rx, ry, rw, rh = lay["roi"]
    print(f"    监听区 {lay['roi']}   输入框 {lay['input']}")
    report("目标行落在监听区内",
           rx <= 1092 and 2021 <= rx + rw and ry <= 673 and 696 <= ry + rh, True)
    report("左侧栏被排除", rx > 231, True)
    report("右侧推广栏被排除", 3347 >= rx + rw, True)
    report("输入框横坐标落在占位符右侧、窗口内",
           1288 < lay["input"][0] < 3864, True)
    report("输入框纵坐标在占位符那一行", 1884 <= lay["input"][1] <= 1916, True)

# ---------------------------------------------------------------- OCR
print("\n== OCR 引擎 ==")
ocr = bw.Ocr(lambda m: print("    ", m))
backend = ocr.load()
print("    引擎 =", backend)

# ---------------------------------------------------------------- 裁剪判定
print("\n== 裁剪判定（ratio=0.45）==")
if os.path.exists(SAMPLE):
    src = Image.open(SAMPLE)
    busy = src.crop((620, 412, 2010, 478))       # 「系统繁忙…」整行
    neutral = src.crop((640, 1126, 2010, 1176))  # 中性文案

    def viewport(busy_on_top: bool) -> Image.Image:
        vp = Image.new("RGB", (1400, 800), "#f7f7f8")
        if busy_on_top:          # 历史里堆着繁忙，最新内容是别的
            vp.paste(busy, (10, 40))
            vp.paste(neutral, (10, 600))
        else:                    # 最新一条就是繁忙
            vp.paste(neutral, (10, 40))
            vp.paste(busy, (10, 520))
        return vp

    def scan(vp, ratio):
        off = int(vp.height * (1 - ratio))
        return bw.App.scan_hits(stub, ocr.run(vp.crop((0, off, vp.width, vp.height))))

    vp_new, vp_old = viewport(False), viewport(True)
    report("最新一条繁忙 -> 全区域命中", stub.scan_hits(ocr.run(vp_new))[1], 1)
    report("最新一条繁忙 -> 下部45%命中", scan(vp_new, 0.45)[1], 1)
    report("历史堆繁忙 -> 全区域命中", stub.scan_hits(ocr.run(vp_old))[1], 1)
    report("历史堆繁忙 -> 下部45%不命中（旧规则会漏）", scan(vp_old, 0.45)[1], 0)
else:
    print("[SKIP] 缺少样例截图：", SAMPLE)

# ---------------------------------------------------------------- 端到端（真实截图）
print("\n== 端到端：真实窗口截图 -> 定位 -> 裁切 -> 命中 ==")
FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "fixtures", "window_busy.png")
if os.path.exists(FIXTURE):
    shot = Image.open(FIXTURE)
    ww, wh = shot.size
    rows = []
    from rapidocr_onnxruntime import RapidOCR
    import numpy as np
    res, _ = RapidOCR(use_angle_cls=False)(np.asarray(shot.convert("RGB")))
    for box, t, _s in res or []:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        rows.append((min(ys), min(xs), max(xs), max(ys), str(t)))
    rows.sort()

    lay2 = bw.derive_layout(rows, ww, wh)
    if lay2 is None:
        report("真实截图能定位", False, True)
    else:
        report("真实截图能定位", True, True)
        qx, qy, qw, qh = lay2["roi"]
        print(f"    截图 {ww}x{wh}  监听区 {lay2['roi']}  输入框 {lay2['input']}")
        roi_text = ocr.run(shot.crop((qx, qy, qx + qw, qy + qh)))
        kw, cnt = stub.scan_hits(roi_text)
        report("监听区裁切后命中恰好 1 处（推广卡片不算）", cnt, 1)
        report("命中关键词", kw, "系统繁忙")
        report("监听区没有套住输入框占位符", qy + qh < 1884, True)
else:
    print("[SKIP] 缺样图：", FIXTURE)

# ---------------------------------------------------------------- 状态机
print("\n== 发送状态机（驱动真实 App.tick）==")
CFG = dict(bw.DEFAULT_CFG)
CFG.update({"cooldown": 25.0, "interval": 3.0, "bottom_only": False,
            "fuzzy": 0.85, "dry_run": False, "send_by": "enter",
            "keywords": list(bw.DEFAULT_KEYWORDS)})

BUSY = "当前使用人数较多，系统繁忙，请稍后重试"
BUSY2 = BUSY + "\n别的内容\n当前使用人数较多，系统繁忙，请稍后重试"   # 两处提示
CALM = "已拷到桌面，抽查中间章节，确认全程渲染正常"
TIMELINE = [
    (1000000, BUSY),    # 0  首次扫描只记基线
    (1000003, BUSY),    # 1  冷却中
    (1000025, BUSY),    # 2  数量没增加，同一处旧提示
    (1000040, CALM),    # 3  提示消失，重新武装
    (1000043, BUSY),    # 4  发送
    (1000046, BUSY),    # 5  冷却中
    (1000071, BUSY2),   # 6  数量增加到 2，发送
    (1000074, BUSY2),   # 7  冷却中
    (1000100, BUSY2),   # 8  数量没增加，静默
    (1000146, BUSY2),   # 9  3 倍冷却兜底，发送
    (1000149, CALM),    # 10 提示消失，重新武装
    (1000152, BUSY),    # 11 冷却中
    (1000178, BUSY),    # 12 发送
]
EXPECT = [4, 6, 9, 12]


class TickStub(KeyStub):
    def __init__(self, scenes):
        KeyStub.__init__(self)
        self.scenes = scenes
        self.i = -1
        self.cfg = CFG
        self.logs = []
        self.sent = 0
        self.last_send_ts = 0.0
        self.last_hit = ""
        self.last_count = 0
        self.last_hit_count = 0
        self.baselined = False
        self.cleared = True
        self.last_ocr_text = ""
        self.ocr = self

    def run(self, img):
        return self.scenes[self.i][1]

    def resolve(self):
        return [0, 0, 100, 100], None, None

    def log(self, msg, tag=""):
        self.logs.append(msg)

    def do_send(self):
        self.sent += 1


fake_clock = [TIMELINE[0][0]]
bw.time = type("T", (), {"time": staticmethod(lambda: fake_clock[0]),
                         "sleep": staticmethod(lambda s: None)})
bw.grab_region = lambda x, y, w, h: Image.new("RGB", (100, 100), "white")

st = TickStub(TIMELINE)
sent_at = []
for idx, (t, _txt) in enumerate(TIMELINE):
    st.i = idx
    fake_clock[0] = t
    before = st.sent
    bw.App.tick(st)
    if st.sent > before:
        sent_at.append(idx)
        print(f"  #{idx:2d} t={t}  发送")
    else:
        print(f"  #{idx:2d} t={t}  静默")

report("发送时机", sent_at, EXPECT)

print("\n结果：", "全部通过" if PASS else "存在失败项")
