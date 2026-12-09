#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DeepSeek Search & Fetch 命令行工具（不依赖 MCP，直接测接口用）

用法：
    set DEEPSEEK_API_KEY=sk-xxxx
    python ds_cli.py search "DeepSeek V4 release" --count 5
    python ds_cli.py search "大模型 site:github.com lang:zh after:2025" --content
    python ds_cli.py fetch https://api-docs.deepseek.com/guides/search
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

BASE = os.environ.get("DEEPSEEK_BASE", "https://api.deepseek.com").rstrip("/")


def post(path, payload, key):
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(body)["error"]["message"]
        except Exception:
            msg = body[:500]
        print("HTTP %s: %s" % (e.code, msg), file=sys.stderr)
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["search", "fetch"])
    ap.add_argument("arg", help="搜索词 或 要抓取的 URL")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--content", action="store_true", help="返回网页正文")
    ap.add_argument("--key", help="覆盖环境变量 DEEPSEEK_API_KEY")
    ap.add_argument("--json", action="store_true", help="输出原始 JSON")
    a = ap.parse_args()

    key = a.key or os.environ.get("DEEPSEEK_API_KEY", "")
    if not key:
        print("缺少 API Key：设置环境变量 DEEPSEEK_API_KEY 或用 --key", file=sys.stderr)
        sys.exit(2)

    if a.cmd == "search":
        data = post("/v1/tools/search",
                    {"query": a.arg, "count": a.count, "need_content": a.content}, key)
        if a.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
            return
        for i, r in enumerate(data.get("results") or [], 1):
            print("%d. %s" % (i, r.get("title")))
            print("   %s" % r.get("url"))
            print("   [权威度 %s | 相关度 %s | %s]" % (r.get("authority"), r.get("rerank_score"), r.get("date")))
            print("   %s" % (r.get("summary") or "")[:300])
            if a.content and r.get("content"):
                print("   正文: %s..." % r["content"][:300])
            print()
    else:
        data = post("/v1/tools/fetch", {"url": a.arg}, key)
        if a.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
            return
        print("标题:", data.get("title"))
        print("-" * 60)
        print(data.get("content", "")[:4000])


if __name__ == "__main__":
    main()
