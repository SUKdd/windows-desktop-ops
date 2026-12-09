# -*- coding: utf-8 -*-
"""等第二次重启：先确认机器下线，再等它稳定回来。"""
import socket, time, sys

HOST = '10.50.73.217'
PORT = 22

def probe():
    try:
        s = socket.create_connection((HOST, PORT), timeout=4)
        s.close()
        return True
    except Exception:
        return False

t0 = time.time()

# 阶段一：等它下线
down_at = None
while time.time() - t0 < 150:
    el = int(time.time() - t0)
    if not probe():
        down_at = el
        print('[%3ds] ★ 已确认机器下线（重启开始）' % el, flush=True)
        break
    print('[%3ds] 还在线，等重启生效...' % el, flush=True)
    time.sleep(5)

if down_at is None:
    print('!! 150 秒内机器一直没下线，重启可能没生效', flush=True)
    sys.exit(3)

# 阶段二：等它回来（连续 3 次探测通过）
ok = 0
while time.time() - t0 < 700:
    el = int(time.time() - t0)
    if probe():
        ok += 1
        print('[%3ds] 端口通 (%d/3)' % (el, ok), flush=True)
        if ok >= 3:
            break
    else:
        ok = 0
        print('[%3ds] 还没起来' % el, flush=True)
    time.sleep(8)

if ok < 3:
    print('!! 超时', flush=True)
    sys.exit(2)

print('等 45 秒让开机流程 + WB_KeepIGfx 任务跑完...', flush=True)
time.sleep(45)
print('★ 可以连接了（下线到恢复共约 %d 秒）' % int(time.time() - t0), flush=True)
