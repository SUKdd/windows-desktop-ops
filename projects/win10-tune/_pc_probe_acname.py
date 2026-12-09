# -*- coding: utf-8 -*-
"""查两件事：
1) 门户各页面(/, /a70.htm, /a79.htm, /a41.js)里到底有没有 wlanacname / wlanacip；
2) chkstatus 里 NID 的正确编码与含义；
3) 主动请求外网站点，看 AC 是否拦截并 302 到带 wlanacname 的门户地址（关键！）。
"""
import http.client, json, re, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
HOST = "172.16.30.98"


def req(host, path, port=80, timeout=8, ua="Mozilla/5.0 (Windows NT 10.0; Win64; x64)"):
    c = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        c.request("GET", path, headers={"User-Agent": ua, "Accept": "*/*",
                                        "Host": host, "Connection": "close"})
        r = c.getresponse()
        hdr = dict((k.lower(), v) for k, v in r.getheaders())
        return r.status, hdr, r.read()
    finally:
        c.close()


print("#" * 70)
print("# 1) 各页面里搜 wlanacname / wlanacip / acname")
KEYS = ["wlanacname", "wlanacip", "acname", "nasname", "nas-name", "sysname",
        "CCLGXYW", "ac_name", "wlan_ac"]
for path in ("/", "/a70.htm", "/a79.htm", "/a40.htm", "/a41.js", "/a43.js"):
    try:
        st, hdr, raw = req(HOST, path)
    except Exception as e:
        print("  %-12s 请求失败 %s" % (path, e))
        continue
    for enc in ("utf-8", "gbk"):
        try:
            body = raw.decode(enc, "replace")
            break
        except Exception:
            body = ""
    hits = {}
    low = body.lower()
    for k in KEYS:
        n = low.count(k.lower())
        if n:
            hits[k] = n
    print("  %-12s HTTP %-3s %6d字节  cookie=%s  命中=%s"
          % (path, st, len(raw),
             ("有" if hdr.get("set-cookie") else "无"),
             hits or "无"))

# 具体看 /a70.htm 里 wlanac 附近的内容
st, hdr, raw = req(HOST, "/a70.htm")
body = raw.decode("gbk", "replace")
print("\n  --- /a70.htm 里 wlanac 相关片段 ---")
for m in re.finditer(r".{90}wlanac.{120}", body, re.I | re.S):
    print("   ..." + m.group(0).replace("\n", " ") + "...")
print("  --- /a70.htm 里所有 <input> ---")
for m in re.finditer(r"<input[^>]*>", body, re.I):
    tag = m.group(0)
    if any(x in tag.lower() for x in ("hidden", "wlan", "ac", "ip", "mac")):
        print("   " + tag[:160])

print()
print("#" * 70)
print("# 2) chkstatus 的 NID / ss1 各编码解码")
st, hdr, raw = req(HOST, "/drcom/chkstatus?callback=dr1003&jsVersion=4.X")
m = re.search(r"^\s*\w+\(([\s\S]*)\)\s*;?\s*$", raw.decode("utf-8", "replace").strip())
if m:
    txt = m.group(1)
    j = json.loads(txt)
    for k in ("NID", "ss1", "ss4", "ss5", "ss6"):
        v = j.get(k)
        print("   %-5s = %r" % (k, v))
    # NID 单独按各编码重解
    mn = re.search(r'"NID"\s*:\s*"([^"]*)"', txt)
    if mn:
        seg = mn.group(1)
        print("   NID 原始串(utf-8 解出来的样子) = %r" % seg)
        try:
            b = seg.encode("utf-8", "surrogateescape")
            for enc in ("gbk", "gb18030", "big5"):
                try:
                    print("   按 %-8s 重解 = %s" % (enc, b.decode(enc, "strict")))
                except Exception as e:
                    print("   按 %-8s 失败 %s" % (enc, e))
        except Exception as e:
            print("   转字节失败 %s" % e)

print()
print("#" * 70)
print("# 3) 主动请求外网，看 AC 是否拦截重定向（关键实验）")
for url_host, path in (("www.msftconnecttest.com", "/redirect"),
                       ("connect.rom.miui.com", "/generate_204"),
                       ("www.baidu.com", "/")):
    try:
        st, hdr, raw = req(url_host, path, timeout=6,
                           ua="Mozilla/5.0 (Windows NT 10.0; Win64; x64)")
        loc = hdr.get("location", "")
        print("   %-26s HTTP %-3s  Location=%s" % (url_host, st, loc or "(无)"))
        if st in (301, 302, 303, 307, 308) and loc:
            low = loc.lower()
            for k in ("wlanacname", "wlanacip", "wlanuserip"):
                mm = re.search(k + r"=([^&]*)", low)
                if mm:
                    print("        ★ 从 Location 里拿到 %s = %s" % (k, mm.group(1)))
        elif st == 200:
            bl = raw.decode("utf-8", "replace")[:200].replace("\n", " ")
            print("        200 正文: %s" % bl)
    except Exception as e:
        print("   %-26s 失败: %s" % (url_host, e))
