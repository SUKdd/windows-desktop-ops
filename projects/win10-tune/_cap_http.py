# -*- coding: utf-8 -*-
"""
从 pktmon 的 etl2txt --hex 输出里，把 HTTP 请求/响应完整还原出来。

为什么能这么做：校园网门户是明文 HTTP，pktmon 又能导出整包 hex，
所以请求行、请求头、表单体、响应体全都能拼回来。

用法：
    pktmon etl2txt <x.etl> -o <x.txt> --hex      # 在目标机器上
    python _cap_http.py <x.txt>                  # 在本机解析

要点：
  · pktmon 文本是 UTF-16LE；每个事件两行（头行 + 载荷行）
  · 同一个包会在多个组件上重复出现（以太网 / WiFi / 各层），按内容去重
  · 载荷按 (方向, 源, 目的, seq) 排序后可把分段 TCP 拼回去
"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HEXLINE = re.compile(r"^\s+0x([0-9a-fA-F]{4}):\s+((?:[0-9a-fA-F]{2,4}\s*)+)$")


def decode_text(raw):
    for enc in ("utf-16", "utf-8-sig", "gbk", "utf-8"):
        try:
            return raw.decode(enc), enc
        except Exception:
            continue
    return raw.decode("latin-1"), "latin-1"


def parse_packets(path, want_port=None):
    """返回 [(时间串, 方向, src, dst, sport, dport, seq, payload_bytes)]"""
    text, enc = decode_text(open(path, "rb").read())
    print("# 文件 %s（按 %s 解码）" % (path, enc))
    lines = text.splitlines()

    events = []            # (header, hexstr)
    cur = None
    for l in lines:
        if "[Microsoft-Windows-PktMon]" in l and "PktGroupId" in l:
            if cur:
                events.append(cur)
            cur = [l, []]
        elif cur is not None:
            m = HEXLINE.match(l)
            if m:
                cur[1].append(m.group(2).replace(" ", ""))
    if cur:
        events.append(cur)
    print("# 事件 %d 个" % len(events))

    out = []
    for hdr, hx in events:
        h = "".join(hx)
        if len(h) < 80:
            continue
        try:
            b = bytes.fromhex(h)
        except Exception:
            continue
        # 方向
        mdir = re.search(r"方向\s*(Tx|Rx)", hdr)
        direction = mdir.group(1) if mdir else "?"
        mt = re.search(r"::\d{4}-\d{2}-\d{2} (\d{2}:\d{2}:\d{2}\.\d+)", hdr)
        ts = mt.group(1) if mt else ""
        # 在包头里找一个像 IPv4 的位置（version=4, IHL>=5, protocol=6）
        ip_off = None
        for off in range(0, min(80, len(b) - 20)):
            if (b[off] >> 4) != 4:
                continue
            ihl = (b[off] & 0x0F) * 4
            if ihl < 20 or off + ihl + 20 > len(b):
                continue
            if b[off + 9] != 6:
                continue
            ip_off = off
            break
        if ip_off is None:
            continue
        ihl = (b[ip_off] & 0x0F) * 4
        total_len = int.from_bytes(b[ip_off + 2:ip_off + 4], "big")
        src = ".".join(str(x) for x in b[ip_off + 12:ip_off + 16])
        dst = ".".join(str(x) for x in b[ip_off + 16:ip_off + 20])
        t = ip_off + ihl
        if t + 20 > len(b):
            continue
        sport = int.from_bytes(b[t:t + 2], "big")
        dport = int.from_bytes(b[t + 2:t + 4], "big")
        doff = (b[t + 12] >> 4) * 4
        seq = int.from_bytes(b[t + 4:t + 8], "big")
        payload = b[t + doff: ip_off + total_len]
        if not payload:
            continue
        if want_port and want_port not in (sport, dport):
            continue
        out.append((ts, direction, src, dst, sport, dport, seq, payload))
    return out


def main():
    path = sys.argv[1]
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 80
    pkts = parse_packets(path, port)

    # 去重（同包在多组件重复出现）
    uniq = {}
    for ts, d, s, ds, sp, dp, seq, pl in pkts:
        uniq.setdefault((d, s, ds, sp, dp, seq, pl), (ts, d, s, ds, sp, dp, seq, pl))
    rows = sorted(uniq.values(), key=lambda r: (r[0], r[6]))
    print("# %d 端口上去重后 %d 个载荷\n" % (port, len(rows)))

    # 按方向把载荷首尾相接，再按 HTTP 报文切开
    for label, pred in (("→ 发往门户（Tx）", lambda r: r[3] == r[5] or r[4] != port),
                        ("← 门户返回（Rx）", lambda r: r[4] == port)):
        segs = [r for r in rows if pred(r)]
        if not segs:
            continue
        print("=" * 78)
        print("%s  共 %d 段" % (label, len(segs)))
        blob = b"".join(r[7] for r in segs)
        # 按 HTTP 报文分块
        parts = re.split(rb"(?=(?:GET|POST|HTTP/1\.[01])\s)", blob)
        for p in parts:
            if not p.strip():
                continue
            head = p[:6]
            if not head.startswith((b"GET", b"POST", b"HTTP/1")):
                continue
            print("-" * 76)
            txt = p.decode("gbk", "replace")
            # 只印前 2500 字符，够看请求行/头/表单
            print(txt[:2500])
    print("=" * 78)


if __name__ == "__main__":
    main()
