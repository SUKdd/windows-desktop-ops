# -*- coding: utf-8 -*-
"""
解析 pktmon format 出来的文本：把 HTTP 请求/响应载荷还原出来。

pktmon 的文本格式每个包会重复出现在多个组件上（以太网/WiFi/各层），
所以按"内容"去重，只留唯一载荷。
用法：python _cap_extract.py <pktmon文本文件>
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

path = sys.argv[1] if len(sys.argv) > 1 else "_portal_cap.txt"
raw = open(path, "rb").read()
text = None
for enc in ("utf-16", "utf-8-sig", "gbk", "utf-8"):
    try:
        text = raw.decode(enc)
        print("# 解码用 %s" % enc)
        break
    except Exception:
        continue
if text is None:
    raise SystemExit("无法解码")

lines = text.splitlines()
print("# 总行数 %d" % len(lines))
print()

# 1) 找出所有带 "HTTP:" 的行，按载荷去重
seen = set()
order = []
for l in lines:
    m = re.search(r"HTTP:\s*([\s\S]*)$", l)
    if not m:
        continue
    s = m.group(1).strip()
    if not s or s in seen:
        continue
    seen.add(s)
    order.append(s)

print("# 唯一 HTTP 载荷 %d 条" % len(order))
for s in order:
    print("=" * 76)
    print(s[:2000])
print()

# 2) 找非 "HTTP:" 形态的明文（有些响应 pktmon 会按 hex/ascii dump 输出）
print("# 另外：含 drcom / login / msga / result 的行（可能是 hex dump 里的可读串）")
keys = ("drcom/login", "drcom/chkstatus", "DDDDD", "upass", "0MKKey",
        "wlan_ac_name", "msga", "user_account", "capture-selftest")
n = 0
seen2 = set()
for l in lines:
    for k in keys:
        if k in l:
            s = l.strip()
            if s in seen2:
                break
            seen2.add(s)
            n += 1
            print("  [%s] %s" % (k, s[:600]))
            break
    if n > 60:
        print("  …（截断）")
        break
