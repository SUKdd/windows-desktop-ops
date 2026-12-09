# -*- coding: utf-8 -*-
"""自测 MCP 服务器：喂三条 JSON-RPC，看返回"""
import json
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(BASE, "server.py")

msgs = [
    {"jsonrpc": "2.0", "id": 1, "method": "initialize",
     "params": {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}}},
    {"jsonrpc": "2.0", "method": "notifications/initialized"},
    {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "deepseek_search", "arguments": {"query": "DeepSeek V4", "count": 2}}},
]

env = dict(os.environ)
env["DEEPSEEK_API_KEY"] = env.get("DEEPSEEK_API_KEY", "sk-invalid-for-test")

inp = "\n".join(json.dumps(m, ensure_ascii=False) for m in msgs) + "\n"
p = subprocess.run([sys.executable, SERVER], input=inp, capture_output=True, text=True,
                   encoding="utf-8", errors="replace", env=env, timeout=120)

print("=== stdout（JSON-RPC 响应）===")
for line in p.stdout.splitlines():
    line = line.strip()
    if not line:
        continue
    try:
        d = json.loads(line)
    except Exception:
        print("!! 非 JSON:", line[:200])
        continue
    if "result" in d and "tools" in d["result"]:
        print("id=%s tools/list -> %s" % (d.get("id"), [t["name"] for t in d["result"]["tools"]]))
    elif "result" in d and "content" in d["result"]:
        txt = d["result"]["content"][0]["text"][:200]
        print("id=%s tools/call isError=%s -> %s" % (d.get("id"), d["result"].get("isError"), txt.replace("\n", " ")))
    else:
        print("id=%s -> %s" % (d.get("id"), json.dumps(d.get("result") or d.get("error"), ensure_ascii=False)[:200]))

print("\n=== stderr ===")
print(p.stderr.strip()[:800])
print("\nrc =", p.returncode)
