# -*- coding: utf-8 -*-
"""在台式机**交互桌面**上启动 AIDA64，并确认传感器数据有没有出来。

为什么不能直接 Start-Process：
从 SSH/服务上下文启动的进程落在「会话 0」，那是看不见的桌面 —— AIDA64 的
界面不会出现，用户也没法用它的面板。用 schtasks /IT 建一个「只在用户登录时
运行」的任务，触发后进程就落在用户自己的 console 会话里。

用法：
    python start_aida.py            # 启动 + 等数据
    python start_aida.py --kill     # 关掉 AIDA64
"""
import argparse
import json
import os
import subprocess
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
AIDA = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.exe'
TASK = 'DeskMonAIDA'


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                       capture_output=True)
    return (r.stdout or b'').decode('gbk', 'replace').strip()


def get_data():
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with op.open('http://127.0.0.1:8777/data', timeout=8) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception as e:
        return {'items': None, 'err': repr(e)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--kill', action='store_true')
    a = ap.parse_args()

    if a.kill:
        ps('Stop-Process -Name aida64 -Force -ErrorAction SilentlyContinue')
        ps('Unregister-ScheduledTask -TaskName %s -Confirm:$false '
           '-ErrorAction SilentlyContinue' % TASK)
        print('(已关掉 AIDA64 并清理任务)')
        return 0

    if not os.path.exists(AIDA):
        print('[!] 没找到 AIDA64：', AIDA)
        return 1

    print('--- 1) 先清掉同名旧任务 ---')
    ps('Unregister-ScheduledTask -TaskName %s -Confirm:$false '
       '-ErrorAction SilentlyContinue' % TASK)

    print('\n--- 2) 建交互式任务并触发 ---')
    # /IT = 只在用户已登录时运行、且跑在用户会话里（这样才能看见窗口）
    r = subprocess.run(
        ['schtasks', '/create', '/tn', TASK, '/tr', '"%s"' % AIDA,
         '/sc', 'once', '/st', '00:00', '/f', '/it'],
        capture_output=True)
    print((r.stdout or b'').decode('gbk', 'replace').strip())
    err = (r.stderr or b'').decode('gbk', 'replace').strip()
    if err:
        print('[stderr]', err[:300])

    r = subprocess.run(['schtasks', '/run', '/tn', TASK], capture_output=True)
    print((r.stdout or b'').decode('gbk', 'replace').strip())

    print('\n--- 3) 等数据（最多 60 秒）---')
    for i in range(12):
        time.sleep(5)
        d = get_data()
        n = len(d.get('items') or [])
        print('  %2d 秒: items=%d  src=%s' % ((i + 1) * 5, n, d.get('src')))
        if n:
            print('\n[OK] 数据已经出来了，%d 条。' % n)
            print('     样本:', ', '.join(
                '%s=%s%s' % (x['label'], x['value'], x.get('unit') or '')
                for x in d['items'][:6]))
            break
    else:
        print('\n[!] 60 秒还没数据。看看 AIDA64 是不是弹了 UAC / 首次运行向导。')
        print(ps("Get-Process -Name aida64 -ErrorAction SilentlyContinue | "
                 "ForEach-Object { 'PID=' + $_.Id + '  会话=' + $_.SessionId }")
              or '(AIDA64 进程根本不在)')
        return 2

    print('\n--- 4) AIDA64 进程落在哪个会话 ---')
    print(ps("Get-Process -Name aida64 -ErrorAction SilentlyContinue | "
             "ForEach-Object { 'PID=' + $_.Id + '  会话=' + $_.SessionId }")
          or '(不在)')
    print('\n任务留着没删（AIDA64 要一直跑才有数据）。想删：'
          'schtasks /delete /tn %s /f' % TASK)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
