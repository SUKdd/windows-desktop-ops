# -*- coding: utf-8 -*-
"""抓包自测用：发一个已知的 HTTP 请求（明文），好比对抓到的包能不能还原出请求行。"""
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
url = "http://172.16.30.98/drcom/chkstatus?callback=dr1003&jsVersion=4.X&MARKER=capture-selftest"
try:
    with urllib.request.urlopen(url, timeout=6) as r:
        print("HTTP", r.status, "len", len(r.read()))
except Exception as e:
    print("失败:", e)
