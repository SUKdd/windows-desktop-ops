# -*- coding: utf-8 -*-
"""测试 SSH 反向隧道：台式机 -> 笔记本:8777 转发到 台式机本地 8777。
如果通，就不需要动台式机防火墙（也就不用管理员权限）。"""
import threading, http.server, time, subprocess, socket, os, signal

KEY = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\win10-tune\_keys\id_wb'
KH = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\win10-tune\_keys\known_hosts'
HOST = 'SKDD@192.168.5.184'
PORT = 8777

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.end_headers()
        self.wfile.write('HELLO-FROM-DESKTOP via tunnel'.encode('utf-8'))
    def log_message(self, *a):
        pass

srv = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
print('台式机 127.0.0.1:%d 已监听' % PORT)

ssh = subprocess.Popen(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                        '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=' + KH,
                        '-o', 'ExitOnForwardFailure=yes', '-N',
                        '-R', '127.0.0.1:%d:127.0.0.1:%d' % (PORT, PORT), HOST],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
time.sleep(4)
print('ssh 进程还在吗:', ssh.poll() is None)
if ssh.poll() is not None:
    print('ssh 退出码', ssh.returncode, ssh.stderr.read().decode('gbk', 'replace')[:400])

remote = ("try { $c = New-Object Net.Sockets.TcpClient; "
          "$iar = $c.BeginConnect('127.0.0.1', %d, $null, $null); "
          "if ($iar.AsyncWaitHandle.WaitOne(4000,$false)) { $c.EndConnect($iar); "
          "  $s=$c.GetStream(); $s.ReadTimeout = 5000; "
          "  $req=[Text.Encoding]::ASCII.GetBytes(\"GET / HTTP/1.0`r`nHost: localhost`r`n`r`n\"); "
          "  $s.Write($req,0,$req.Length); $s.Flush(); "
          "  $b=New-Object byte[] 512; $n=$s.Read($b,0,512); "
          "  'RECV: ' + ([Text.Encoding]::UTF8.GetString($b,0,$n) -replace \"`r`n\",' | ') } "
          "else { 'FAIL: 隧道未通' } } catch { 'FAIL: ' + $_.Exception.Message } "
          "finally { $c.Close() }") % PORT

r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=' + KH,
                    HOST, remote], capture_output=True, timeout=45)
print('笔记本侧:', r.stdout.decode('gbk', 'replace').strip())
print('err:', r.stderr.decode('gbk', 'replace').strip()[:200])

ssh.terminate()
try:
    ssh.wait(timeout=5)
except Exception:
    ssh.kill()
srv.shutdown()
print('测试结束')
