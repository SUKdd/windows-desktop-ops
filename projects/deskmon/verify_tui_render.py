# -*- coding: utf-8 -*-
"""终端看板的「排版自检」：不依赖任何真实窗口，直接调 render() 验算。

为什么要它：终端看板是靠 '\033[H' 回到左上角逐帧重画的。
- 只要有一行**超过画布宽度**，控制台会自己折行 → 行数变多 → 定位全乱；
- 只要总行数**超过窗口高度**，光标换行会把窗口顶上去 → 下一帧开始整屏往上漂。

这两种错都不会报异常，只会「看起来乱」，所以必须用断言卡住。
用法：
    python verify_tui_render.py            # 用台式机本机的 /data 真实数据
    python verify_tui_render.py --url ...  # 换数据源
    python verify_tui_render.py --offline  # 不联网，用假数据（验证「无数据」分支）
"""
import argparse
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deskmon_tui as T          # noqa: E402

ANSI_RE = re.compile(r'\033\[[0-9;]*m')

# 覆盖到「笔记本 1366x768 撑满」到「远古小终端」的全部尺寸
SIZES = [(200, 50), (168, 45), (150, 48), (136, 40), (120, 40), (110, 34),
         (100, 34), (92, 30), (80, 25), (70, 24), (60, 30), (50, 20),
         (40, 15), (30, 10)]


def disp_width(s):
    s = ANSI_RE.sub('', s)
    n = 0
    for ch in s:
        n += 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1
    return n


def check(j, tag):
    bad = []
    for w, h in SIZES:
        lines = T.render(j, w, h)
        for i, ln in enumerate(lines):
            if disp_width(ln) > w:
                bad.append('%s %dx%d 第%d行 宽%d > %d' % (tag, w, h, i, disp_width(ln), w))
        if len(lines) > h:
            bad.append('%s %dx%d 行数 %d > %d' % (tag, w, h, len(lines), h))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default=T.DEFAULT_URL)
    ap.add_argument('--offline', action='store_true',
                    help='不联网，只验「无数据」分支')
    a = ap.parse_args()

    fake_empty = {'items': None, 'age': 99,
                  'err': '连不上台式机看板服务：[WinError 10061] 拒绝连接'}

    problems = check(fake_empty, '无数据')

    if a.offline:
        print('（离线模式：跳过真实数据）')
    else:
        try:
            j = T.fetch(a.url)
        except Exception as e:
            print('[!] 取不到数据：%r' % (e,))
            print('    台式机看板服务没起来？先 python deskmon_server.py --probe 看看。')
            return 1
        n = len(j.get('items') or [])
        print('数据源 %s：%d 条，age=%.1fs，src=%s'
              % (a.url, n, j.get('age', -1), j.get('src')))
        if n:
            problems += check(j, '有数据')

    if problems:
        print('\n[FAIL] 排版越界 %d 处：' % len(problems))
        for p in problems[:20]:
            print('  -', p)
        return 1

    print('\n[PASS] %d 种画布尺寸 × 全部分支：没有一行超宽、没有一帧超行。'
          % len(SIZES))
    return 0


if __name__ == '__main__':
    sys.exit(main())
