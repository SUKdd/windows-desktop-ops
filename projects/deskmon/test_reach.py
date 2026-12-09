# -*- coding: utf-8 -*-
"""测试：台式机开端口，笔记本能否直连（远端用带超时的异步 connect，避免挂死）。"""
import threading, http.server, time, subprocess

KEY = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\win10-tune\_keys\id_wb'
KH = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\win10-tune\_keys\known_hosts'
HOST = 'SKDD@192.168.5.184'
PORT = 8777

class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header('Content-Type', 'text/plain'); self.end_headers()
        self.wfile.write(b'HELLO-FROM-DESKTOP')
    def log_message(self, *a):
        pass

srv = http.server.ThreadingHTTPServer(('0.0.0.0', PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
time.sleep(0.5)
print('台式机 0.0.0.0:%d 已监听' % PORT)

remote = (
    "$c = New-Object System.Net.Sockets.TcpClient; "
    "try { "
    "  $iar = $c.BeginConnect('10.50.68.165', %d, $null, $null); "
    "  if ($iar.AsyncWaitHandle.WaitOne(4000, $false)) { "
    "     $c.EndConnect($iar); "
    "     $s = $c.GetStream(); Start-Sleep -Milliseconds 300; "
    "     $b = New-Object byte[] 64; $n = $s.Read($b,0,64); "
    "     'RECV: ' + [Text.Encoding]::ASCII.GetString($b,0,$n) "
    "  } else { 'FAIL: 连接超时(被防火墙丢弃)' } "
    "} catch { 'FAIL: ' + $_.Exception.Message } finally { $c.Close() }"
) % PORT

r = subprocess.run(['ssh', '-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10',
                    '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=' + KH,
                    HOST, remote],
                   capture_output=True, timeout=45)
print('stdout:', r.stdout.decode('gbk', 'replace').strip())
print('stderr:', r.stderr.decode('gbk', 'replace').strip()[:300])
srv.shutdown()
