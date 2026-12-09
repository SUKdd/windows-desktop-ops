import os
import psutil
import sys

me = os.getpid()
killed = []
for p in psutil.process_iter(['pid', 'name', 'cmdline']):
    if p.info['pid'] == me:
        continue
    try:
        c = ' '.join(p.info['cmdline'] or [])
    except Exception:
        continue
    hit = ('media_server.py' in c) or ('start_all.py' in c) or \
          ('8899:127.0.0.1:8899' in c) or ('-R 8899:127.0.0.1:8899' in c)
    if hit:
        try:
            print('停止', p.info['pid'], c[:90])
            p.kill()
            killed.append(p.info['pid'])
        except Exception as e:
            print('失败', p.info['pid'], e)
if not killed:
    print('没有正在运行的媒体库进程。')
