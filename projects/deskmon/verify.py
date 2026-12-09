# -*- coding: utf-8 -*-
"""端到端验证：台式机本地 + 笔记本侧（走反向隧道）能不能打开看板。"""
import json, os, subprocess, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
PORT = 8777
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # 绕过 Clash 代理


def local(url):
    try:
        return OPENER.open(url, timeout=6).read().decode('utf-8', 'replace')
    except Exception as e:
        return 'ERR %r' % (e,)


def remote(ps_cmd):
    r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                        '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL',
                        HOST, ps_cmd], capture_output=True, timeout=60)
    return r.stdout.decode('gbk', 'replace').strip(), r.stderr.decode('gbk', 'replace').strip()


print('=== 1) 台式机本地 ===')
print('  /health ->', local('http://127.0.0.1:%d/health' % PORT)[:80])
d = local('http://127.0.0.1:%d/data' % PORT)
try:
    j = json.loads(d)
    print('  /data   -> host=%s err=%r items=%s' % (j['host'], j['err'], (len(j['items']) if j['items'] else None)))
except Exception:
    print('  /data   ->', d[:200])
print('  首页长度 ->', len(local('http://127.0.0.1:%d/' % PORT)))

print('\n=== 2) 笔记本侧（走反向隧道 http://127.0.0.1:%d/）===' % PORT)
ps = ('$c = New-Object Net.Sockets.TcpClient; try { '
      "$iar=$c.BeginConnect('127.0.0.1',%d,$null,$null); "
      'if($iar.AsyncWaitHandle.WaitOne(5000,$false)){ $c.EndConnect($iar); '
      '$s=$c.GetStream(); $s.ReadTimeout=8000; '
      "$req=[Text.Encoding]::ASCII.GetBytes(\"GET /data HTTP/1.0`r`nHost: localhost`r`n`r`n\"); "
      '$s.Write($req,0,$req.Length); $s.Flush(); '
      '$ms=New-Object IO.MemoryStream; $b=New-Object byte[] 4096; '
      'while(($n=$s.Read($b,0,4096)) -gt 0){ $ms.Write($b,0,$n) }; '
      '[Text.Encoding]::UTF8.GetString($ms.ToArray()) } else { "FAIL: 隧道没通" } '
      '} catch { "FAIL: " + $_.Exception.Message } finally { $c.Close() }') % PORT
out, err = remote(ps)
print(out[:1200])
if err:
    print('  [stderr]', err[:200])

print('\n=== 3) 隧道进程 ===')
r = subprocess.run(['powershell', '-NoProfile', '-Command',
                    "Get-Process pythonw -ErrorAction SilentlyContinue | Select-Object Id,StartTime | Format-Table -AutoSize | Out-String"],
                   capture_output=True)
print(r.stdout.decode('gbk', 'replace'))
log = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'DeskMon', '_logs', 'tunnel.log')
if os.path.exists(log):
    print('--- tunnel.log 末尾 ---')
    raw = open(log, 'rb').read()
    try:
        txt = raw.decode('gbk')
    except UnicodeDecodeError:
        txt = raw.decode('utf-8', 'replace')
    print('\n'.join(txt.splitlines()[-6:]))
