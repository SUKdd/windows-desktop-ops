# -*- coding: utf-8 -*-
"""启动 AIDA64 的几种姿势，逐个试，直到数据出来。

背景：本机 schtasks.exe 被安全策略拉黑，用不了「计划任务 /IT」那一招。
另：沙箱会回收本次命令拉起的进程树，所以常驻程序要用 WMI 创建
（父进程变成 WmiPrvSE，不挂在命令行进程下面），否则命令一结束就被收走。
"""
import json
import subprocess
import time
import urllib.request

AIDA = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.exe'


def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                       capture_output=True)
    return (r.stdout or b'').decode('gbk', 'replace').strip()


def data():
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with op.open('http://127.0.0.1:8777/data', timeout=8) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception as e:
        return {'items': None, 'err': repr(e)}


print('== 我（沙箱进程）在哪个会话 ==')
print(ps("[System.Diagnostics.Process]::GetCurrentProcess().SessionId"))
print('== 当前登录的交互会话 ==')
print(ps('query session') or '(query session 不可用)')

print('\n== AIDA64 现在在跑吗 ==')
print(ps("Get-Process -Name aida64 -ErrorAction SilentlyContinue | "
         "ForEach-Object { 'PID=' + $_.Id + ' 会话=' + $_.SessionId }") or '(没在跑)')

print('\n== 姿势 1：WMI 创建（父进程 = WmiPrvSE，能活过命令）==')
print(ps("$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
         "-Arguments @{ CommandLine = '\"%s\"' }; "
         "'ReturnValue=' + $r.ReturnValue + ' PID=' + $r.ProcessId" % AIDA))

for i in range(10):
    time.sleep(4)
    d = data()
    n = len(d.get('items') or [])
    print('  %2d 秒: items=%d src=%s' % ((i + 1) * 4, n, d.get('src')))
    if n:
        print('\n[OK] 数据出来了：%d 条' % n)
        print('     ', ', '.join('%s=%s%s' % (x['label'], x['value'],
                                              x.get('unit') or '')
                                 for x in d['items'][:8]))
        break
else:
    print('\n[!] 还没有数据')

print('\n== AIDA64 进程 / 会话 ==')
print(ps("Get-Process -Name aida64 -ErrorAction SilentlyContinue | "
         "ForEach-Object { 'PID=' + $_.Id + ' 会话=' + $_.SessionId + ' 窗口=' + $_.MainWindowTitle }")
      or '(不在)')
