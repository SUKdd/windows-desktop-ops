# -*- coding: utf-8 -*-
"""等老机器重启回来（防假信号版）：
   必须连续 3 次探测到端口开放（每次间隔 10 秒）才算真的起来了。"""
import socket, time, sys

HOST = '10.50.73.217'
PORT = 22
MAX_WAIT = 600
NEED_OK  = 3
SETTLE   = 45

def probe():
    try:
        s = socket.create_connection((HOST, PORT), timeout=4)
        s.close()
        return True
    except Exception:
        return False

t0 = time.time()
ok_streak = 0
down_seen = False

while time.time() - t0 < MAX_WAIT:
    el = int(time.time() - t0)
    up = probe()
    if not up:
        down_seen = True
        ok_streak = 0
        print('[%3ds] 端口不通%s' % (el, '（已确认机器下线，重启中）' if down_seen else ''), flush=True)
    else:
        ok_streak += 1
        print('[%3ds] 端口通 (%d/%d)' % (el, ok_streak, NEED_OK), flush=True)
        if ok_streak >= NEED_OK:
            break
    time.sleep(10)

if ok_streak < NEED_OK:
    print('!! 超时：%d 秒内没等到稳定恢复' % MAX_WAIT, flush=True)
    sys.exit(2)

print('端口已稳定。等 %d 秒让开机流程跑完...' % SETTLE, flush=True)
time.sleep(SETTLE)
print('★ 可以连接了（从开始等待共约 %d 秒）' % int(time.time() - t0), flush=True)
