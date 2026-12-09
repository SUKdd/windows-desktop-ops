# -*- coding: utf-8 -*-
"""等老机器重启回来：轮询 SSH 端口，起来了再多等一会儿让开机流程跑完。"""
import socket, time, sys

HOST = '10.50.73.217'
PORT = 22
MAX_WAIT = 480          # 最多等 8 分钟
SETTLE   = 30           # 端口通了之后再等 30 秒，让桌面/网络稳定

t0 = time.time()
up_at = None
while time.time() - t0 < MAX_WAIT:
    el = int(time.time() - t0)
    try:
        s = socket.create_connection((HOST, PORT), timeout=3)
        s.close()
        up_at = el
        print('[%3ds] ★ SSH 端口 %d 已开放' % (el, PORT), flush=True)
        break
    except Exception as e:
        print('[%3ds] 还没起来 (%s)' % (el, e.__class__.__name__), flush=True)
        time.sleep(10)

if up_at is None:
    print('!! 超时：%d 秒内 SSH 端口一直没起来' % MAX_WAIT, flush=True)
    sys.exit(2)

print('等 %d 秒让开机流程跑完...' % SETTLE, flush=True)
time.sleep(SETTLE)
print('可以连接了（从重启开始共约 %d 秒）' % int(time.time() - t0), flush=True)
