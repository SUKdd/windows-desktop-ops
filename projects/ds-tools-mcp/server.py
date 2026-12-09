#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DeepSeek Search & Fetch —— 零依赖 MCP stdio 服务器

协议：MCP over stdio（按行分隔的 JSON-RPC 2.0）
暴露两个工具：
  deepseek_search  -> POST https://api.deepseek.com/v1/tools/search
  deepseek_fetch   -> POST https://api.deepseek.com/v1/tools/fetch

环境变量：
  DEEPSEEK_API_KEY  必填，DeepSeek 控制台创建
  DEEPSEEK_BASE     可选，默认 https://api.deepseek.com

注意：stdout 只允许输出 JSON-RPC 报文，日志一律走 stderr。
"""
import json
import os
import sys
import urllib.error
import urllib.request

# Windows 上 sys.stdout 默认按本地代码页（GBK）编码，而 MCP 协议是 UTF-8
# 不重设会导致中文输出全变乱码
try:
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = os.environ.get("DEEPSEEK_BASE", "https://api.deepseek.com").rstrip("/")
KEY = os.environ.get("DEEPSEEK_API_KEY", "").strip()
TIMEOUT = float(os.environ.get("DEEPSEEK_TIMEOUT", "60"))

SERVER_NAME = "deepseek-tools"
SERVER_VERSION = "1.0.0"


def log(*a):
    print("[deepseek-tools]", *a, file=sys.stderr, flush=True)


def post(path, payload):
    if not KEY:
        raise RuntimeError("缺少环境变量 DEEPSEEK_API_KEY")
    url = BASE + path
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url, data=data,
        headers={"Authorization": "Bearer " + KEY, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        try:
            err = json.loads(body)["error"]["message"]
        except Exception:
            err = body[:500]
        raise RuntimeError("HTTP %s: %s" % (e.code, err))


def do_search(args):
    payload = {"query": args["query"]}
    if args.get("count") is not None:
        payload["count"] = int(args["count"])
    if args.get("need_content"):
        payload["need_content"] = True
    if args.get("ori_question"):
        payload["ori_question"] = args["ori_question"]
    if args.get("localization"):
        payload["localization"] = args["localization"]

    data = post("/v1/tools/search", payload)
    results = data.get("results") or []
    if not results:
        return "没有搜到结果。"

    out = ["共 %d 条结果：" % len(results), ""]
    for i, r in enumerate(results, 1):
        out.append("### %d. %s" % (i, r.get("title") or "(无标题)"))
        out.append("- URL: %s" % (r.get("url") or ""))
        meta = []
        if r.get("site_name"):
            meta.append("来源: %s" % r["site_name"])
        if r.get("date"):
            meta.append("时间: %s" % r["date"])
        if r.get("authority") is not None:
            meta.append("权威度: %s" % r["authority"])
        if r.get("rerank_score") is not None:
            meta.append("相关度: %s" % r["rerank_score"])
        if meta:
            out.append("- " + " | ".join(meta))
        if r.get("summary"):
            out.append("")
            out.append(r["summary"])
        if r.get("content"):
            out.append("")
            out.append("正文片段：")
            out.append(r["content"][:4000])
        out.append("")
    return "\n".join(out)


def do_fetch(args):
    data = post("/v1/tools/fetch", {"url": args["url"]})
    title = data.get("title") or ""
    content = data.get("content") or ""
    head = "# %s\n\n" % title if title else ""
    return head + content


TOOLS = [
    {
        "name": "deepseek_search",
        "description": (
            "用 DeepSeek 自研搜索引擎检索实时网页，返回结构化结果（标题/URL/摘要/可选正文）。"
            "query 支持 site: / -site: / -词 / \"精确短语\" / lang:zh,en / after:2025 / before:2026-06 等操作符。"
            "按成功请求计费（$0.75 / 1000 次），QPS 5。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "搜索词，1~128 字符，支持检索操作符"},
                "count": {"type": "integer", "description": "返回条数 1~50，默认 10（不影响计费）"},
                "need_content": {"type": "boolean", "description": "是否返回网页正文 content，默认 false"},
                "ori_question": {"type": "string", "description": "触发这次搜索的用户原始问题，帮助理解意图"},
                "localization": {"type": "string", "description": "可选 IP，用于本地化搜索结果"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "deepseek_fetch",
        "description": (
            "抓取单个网页并返回 Markdown（title + content）。"
            "受目标站点可访问性与策略约束；按成功请求计费（$0.75 / 1000 次），QPS 5，且有按域名的额外限流。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "要抓取的 http/https URL，最长 8192 字符"},
            },
            "required": ["url"],
        },
    },
]


def handle(msg):
    method = msg.get("method")
    mid = msg.get("id")

    if method == "initialize":
        params = msg.get("params") or {}
        return {
            "jsonrpc": "2.0", "id": mid,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            },
        }

    if method in ("notifications/initialized", "initialized"):
        return None

    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}

    if method == "tools/call":
        params = msg.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "deepseek_search":
                text = do_search(args)
            elif name == "deepseek_fetch":
                text = do_fetch(args)
            else:
                raise RuntimeError("未知工具: %s" % name)
            return {"jsonrpc": "2.0", "id": mid,
                    "result": {"content": [{"type": "text", "text": text}], "isError": False}}
        except Exception as e:
            return {"jsonrpc": "2.0", "id": mid,
                    "result": {"content": [{"type": "text", "text": "调用失败: %s" % e}], "isError": True}}

    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid,
            "error": {"code": -32601, "message": "Method not found: %s" % method}}


def main():
    log("started, base=%s, key=%s" % (BASE, "已配置" if KEY else "缺失"))
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception as e:
            log("bad json:", e)
            continue
        try:
            resp = handle(msg)
        except Exception as e:
            log("handler error:", e)
            resp = {"jsonrpc": "2.0", "id": msg.get("id"),
                    "error": {"code": -32603, "message": str(e)}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
