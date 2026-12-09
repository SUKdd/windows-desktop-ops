# -*- coding: utf-8 -*-
"""试一条跨平台都可行的取 AC 名字的办法：直连门户 IP，但伪造 Host 为外网站点，
看门户/AC 是否按"被拦截的外网请求"处理并 302 到带 wlanacname 的地址。
顺带取回 PC 版登录日志的失败原文。"""
import http.client, os, re, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HOST = "172.16.30.98"


def req(host, path, host_header=None, timeout=7):
    c = http.client.HTTPConnection(host, 80, timeout=timeout)
    try:
        h = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
             "Accept": "*/*", "Connection": "close"}
        if host_header:
            h["Host"] = host_header
        c.request("GET", path, headers=h)
        r = c.getresponse()
        hdr = dict((k.lower(), v) for k, v in r.getheaders())
        return r.status, hdr, r.read()
    finally:
        c.close()


print("#" * 70)
print("# A) 伪造 Host 请求门户，看是否给出带 wlanacname 的重定向")
CASES = [
    ("/", "www.baidu.com"),
    ("/a79.htm", "www.baidu.com"),
    ("/", "connect.rom.miui.com"),
    ("/generate_204", "connect.rom.miui.com"),
    ("/redirect", "www.msftconnecttest.com"),
    ("/", "www.msftconnecttest.com"),
]
for path, hh in CASES:
    try:
        st, hdr, raw = req(HOST, path, hh)
    except Exception as e:
        print("   %-22s Host=%-24s 失败 %s" % (path, hh, e))
        continue
    loc = hdr.get("location", "")
    body = raw.decode("gbk", "replace")
    extra = ""
    if not loc:
        mm = re.search(r"""(?:location\s*\.\s*(?:href|replace)\s*[=(]|url\s*=\s*)\s*['"]([^'"]+)['"]""",
                       body, re.I)
        if mm:
            extra = "  JS跳转=" + mm.group(1)[:110]
        mm2 = re.search(r"""<meta[^>]+http-equiv=['"]?refresh['"]?[^>]+url=([^'">\s]+)""",
                        body, re.I)
        if mm2:
            extra += "  meta刷新=" + mm2.group(1)[:110]
    print("   %-22s Host=%-24s HTTP %-3s  %3d字节  Location=%s%s"
          % (path, hh, st, len(raw), (loc[:110] or "(无)"), extra))
    if "wlanacname" in (loc + body).lower():
        m = re.search(r"wlanacname=([^&'\"\s>]*)", loc + body, re.I)
        print("        ★★ 拿到 wlanacname = %s" % (m.group(1) if m else "?"))

print()
print("#" * 70)
print("# B) PC 版登录日志里的失败原文（最后 60 行）")
log = r"C:\更新改造\cust-campus-net-login\core\login.log"
# 更新改造目录下可能不叫这个名，兜底找一找
cands = [log,
         r"C:\更新改造\cust-campus-net-login\login.log",
         r"C:\更新改造\win10-tune\login.log"]
found = None
for c in cands:
    if os.path.isfile(c):
        found = c
        break
if not found:
    # 全盘粗找
    for base in (r"C:\更新改造", os.path.expanduser("~")):
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ("node_modules", ".git", "__pycache__")]
            if "login.log" in files:
                found = os.path.join(root, "login.log")
                break
        if found:
            break
print("日志文件: %s" % (found or "未找到"))
if found:
    with open(found, encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    print("共 %d 行，尾部：" % len(lines))
    for l in lines[-60:]:
        print("   " + l.rstrip()[:180])
