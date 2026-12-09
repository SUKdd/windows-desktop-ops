#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""双向剪贴板同步：本机 <-> 笔记本。

链路
  笔记本的 OpenSSH 把登录进程放进交互 Session（实测 SessionId=1 / SESSIONNAME=Console），
  SSH 侧 Get-Clipboard / Set-Clipboard 直接作用于真实桌面的剪贴板。
  该服务端不转发流式 stdin（实测只有 EOF 才送达），所以不走 stdin 命令通道，改用：
    1) 一条常驻 ssh 在远端跑代理，监听 127.0.0.1:48711
    2) 一条 ssh -N -L 把该端口映射到本机
    3) 本机连上去，一条 TCP 连接双向跑：S:<b64> 上行设置，D:<b64> 下行推送
  代理与连接同生共死：连接断了代理自己退出，不留孤儿进程。

用法
  python clipsync.py                  常驻同步
  python clipsync.py --duration 30    跑 30 秒后退出
  python clipsync.py push "文本"       单次推送到笔记本
  python clipsync.py pull             单次把笔记本剪贴板拉到本机
  python clipsync.py selftest         双向往返验证
"""

import argparse
import base64
import ctypes
import ctypes.wintypes as wt
import os
import queue
import socket
import subprocess

# 无窗创建子进程：pythonw 下启动 ssh.exe 否则会弹一个控制台窗口
CREATE_NO_WINDOW = 0x08000000
import sys
import threading
import time
import traceback

HOST = os.environ.get('CLIPSYNC_HOST', 'laptop')
KEY = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    '..', 'win10-tune', '_keys', 'id_wb'))
MAXLEN = 256 * 1024
REMOTE_PORT = 48711
DEFAULT_LOCAL_PORT = 48711

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, 'sync.log')

_u32 = ctypes.windll.user32
_k32 = ctypes.windll.kernel32
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
_u32.OpenClipboard.argtypes = [wt.HWND]
_u32.OpenClipboard.restype = wt.BOOL
_u32.GetClipboardData.argtypes = [wt.UINT]
_u32.GetClipboardData.restype = wt.HANDLE
_u32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
_u32.SetClipboardData.restype = wt.HANDLE
_u32.EmptyClipboard.restype = wt.BOOL
_k32.GlobalAlloc.argtypes = [wt.UINT, ctypes.c_size_t]
_k32.GlobalAlloc.restype = wt.HANDLE
_k32.GlobalLock.argtypes = [wt.HGLOBAL]
_k32.GlobalLock.restype = ctypes.c_void_p
_k32.GlobalUnlock.argtypes = [wt.HGLOBAL]
_k32.GlobalUnlock.restype = wt.BOOL


def _open(retries=12, delay=0.012):
    for _ in range(retries):
        if _u32.OpenClipboard(None):
            return True
        time.sleep(delay)
    return False


def get_clip_text():
    """返回剪贴板文本；非文本内容或占用冲突时返回 None。"""
    if not _open():
        return None
    try:
        h = _u32.GetClipboardData(CF_UNICODETEXT)
        if not h:
            return None
        p = _k32.GlobalLock(h)
        if not p:
            return None
        try:
            return ctypes.wstring_at(p)
        finally:
            _k32.GlobalUnlock(h)
    finally:
        _u32.CloseClipboard()


def set_clip_text(text):
    if text is None:
        return False
    if not _open():
        return False
    try:
        _u32.EmptyClipboard()
        buf = text.encode('utf-16-le') + b'\x00\x00'
        h = _k32.GlobalAlloc(GMEM_MOVEABLE, len(buf))
        if not h:
            return False
        p = _k32.GlobalLock(h)
        if not p:
            return False
        ctypes.memmove(p, buf, len(buf))
        _k32.GlobalUnlock(h)
        return bool(_u32.SetClipboardData(CF_UNICODETEXT, h))
    finally:
        _u32.CloseClipboard()


def _ssh_base():
    cmd = ['ssh', '-T', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=no',
           '-o', 'ServerAliveInterval=20', '-o', 'ServerAliveCountMax=3',
           '-o', 'ConnectTimeout=10']
    if os.path.exists(KEY):
        cmd += ['-i', KEY]
    return cmd


def ps_enc(ps_text):
    return base64.b64encode(ps_text.encode('utf-16-le')).decode('ascii')


def ssh_cmd(ps_text):
    return _ssh_base() + [HOST, 'powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand ' + ps_enc(ps_text)]


PS_AGENT = r'''
$ErrorActionPreference = 'SilentlyContinue'
$port = %d
$logf = Join-Path $env:TEMP 'wbclip_agent.log'
function W($m) { try { Add-Content -Path $logf -Value ((Get-Date).ToString('HH:mm:ss.fff') + ' ' + $m) } catch { } }
$listener = New-Object Net.Sockets.TcpListener([Net.IPAddress]::Loopback, $port)
try { $listener.Start() } catch { W ('listen fail: ' + $_.Exception.Message); exit 1 }
W 'listening'
$idle = (Get-Date).AddSeconds(120)
while ($true) {
  while (-not $listener.Pending()) {
    if ((Get-Date) -gt $idle) { W 'idle exit'; exit 0 }
    Start-Sleep -Milliseconds 150
  }
  $client = $listener.AcceptTcpClient()
  $client.NoDelay = $true
  $sock = $client.Client
  $stream = $client.GetStream()
  $buf = New-Object byte[] 65536
  $sb = New-Object Text.StringBuilder
  $last = [string][char]1
  $alive = $true
  $why = 'unknown'
  W 'client connected'
  while ($alive) {
    try {
      if ($sock.Poll(0, [Net.Sockets.SelectMode]::SelectRead)) {
        if ($sock.Available -le 0) { $why = 'peer closed'; $alive = $false; break }
        while ($true) {
          $avail = $sock.Available
          if ($avail -le 0) { break }
          $n = $stream.Read($buf, 0, [Math]::Min($avail, $buf.Length))
          if ($n -le 0) { break }
          $null = $sb.Append([Text.Encoding]::ASCII.GetString($buf, 0, $n))
        }
        $s = $sb.ToString()
        $null = $sb.Clear()
        while ($s.Contains("`n")) {
          $i = $s.IndexOf("`n")
          $line = $s.Substring(0, $i)
          $s = $s.Substring($i + 1)
          if ($line.StartsWith('S:')) {
            $txt = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($line.Substring(2)))
            for ($k = 0; $k -lt 8; $k++) {
              try { Set-Clipboard -Value $txt; break } catch { Start-Sleep -Milliseconds 70 }
            }
            $last = $txt
            $ack = [Text.Encoding]::ASCII.GetBytes("A`n")
            $stream.Write($ack, 0, $ack.Length)
            $stream.Flush()
          }
        }
        if ($s.Length -gt 0) { $null = $sb.Append($s) }
      }
      $c = $null
      try { $c = Get-Clipboard -Raw } catch { $c = $null }
      if ($null -ne $c -and $c -ne $last) {
        $last = $c
        $out = [Text.Encoding]::ASCII.GetBytes('D:' + [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($c)) + "`n")
        $stream.Write($out, 0, $out.Length)
        $stream.Flush()
      }
    } catch { $why = 'loop error: ' + $_.Exception.Message; $alive = $false }
    Start-Sleep -Milliseconds 120
  }
  W ('client gone: ' + $why)
  try { $client.Close() } catch { }
  $idle = (Get-Date).AddSeconds(120)
}
''' % REMOTE_PORT


def log(direction, text):
    ts = time.strftime('%H:%M:%S') + ('.%03d' % (int(time.time() * 1000) % 1000))
    preview = text.replace('\r', '').replace('\n', ' \u00b6 ')[:48]
    line = '%s %s %5d字  %s' % (ts, direction, len(text), preview)
    print(line, flush=True)
    try:
        with open(LOG, 'a', encoding='utf-8') as fh:
            fh.write(line + '\n')
    except OSError:
        pass


def _free_port(start):
    for port in range(start, start + 12):
        s = socket.socket()
        try:
            s.bind(('127.0.0.1', port))
            return port
        except OSError:
            continue
        finally:
            s.close()
    return start


class Link:
    """远端代理 + SSH 端口转发 + 一条 TCP 连接。"""

    def __init__(self, verbose=True):
        self.verbose = verbose
        self.sock = None
        self.agent = None
        self.fwd = None
        self.local_port = DEFAULT_LOCAL_PORT
        self.data_q = queue.Queue()
        self.ack_q = queue.Queue()
        self._send_lock = threading.Lock()
        self.dead = False

    def _say(self, msg):
        if self.verbose:
            print(msg, flush=True)

    def _spawn_agent(self):
        try:
            self.agent = subprocess.Popen(ssh_cmd(PS_AGENT), stdin=subprocess.DEVNULL,
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                          creationflags=CREATE_NO_WINDOW)
        except OSError as e:
            self._say('[agent] 启动失败: %s' % e)
            self.agent = None

    def _spawn_fwd(self):
        self.local_port = _free_port(DEFAULT_LOCAL_PORT)
        cmd = _ssh_base() + ['-N', '-L', '%d:127.0.0.1:%d' % (self.local_port, REMOTE_PORT), HOST]
        try:
            self.fwd = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=CREATE_NO_WINDOW)
        except OSError as e:
            self._say('[fwd] 启动失败: %s' % e)
            self.fwd = None

    def connect(self, timeout=25):
        self.dead = False
        self.local_port = DEFAULT_LOCAL_PORT
        # 端口上可能还活着上一次的代理/转发，能直接接上就别再起新的（避免端口抢占导致的启动抖动）
        if self._attach(2):
            return True
        self._spawn_agent()
        self._spawn_fwd()
        return self._attach(timeout)

    def _attach(self, timeout=10):
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                s = socket.create_connection(('127.0.0.1', self.local_port), timeout=3)
                s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                s.settimeout(None)
                self.sock = s
                self.dead = False
                threading.Thread(target=self._reader, args=(s,), daemon=True).start()
                return True
            except OSError:
                time.sleep(0.5)
        return False

    def reconnect(self):
        """先原地重连（代理通常还活着），失败再整条链路重启。"""
        try:
            if self.sock:
                self.sock.close()
        except Exception:
            pass
        self.sock = None
        if self._attach(8):
            return True
        self.close()
        time.sleep(1.5)
        return self.connect()

    def _reader(self, s):
        buf = b''
        try:
            while True:
                try:
                    chunk = s.recv(65536)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if not chunk:
                    break
                buf += chunk
                while b'\n' in buf:
                    line, buf = buf.split(b'\n', 1)
                    line = line.strip()
                    if line.startswith(b'D:'):
                        try:
                            self.data_q.put(base64.b64decode(line[2:]).decode('utf-8', 'replace'))
                        except Exception:
                            pass
                    elif line == b'A':
                        self.ack_q.put(1)
        finally:
            self.dead = True
            self.data_q.put(None)

    def send_up(self, text, timeout=3.0):
        if self.sock is None or self.dead:
            return False
        body = base64.b64encode(text.encode('utf-8')).decode('ascii')
        payload = ('S:' + body + '\n').encode('ascii')
        with self._send_lock:
            try:
                self.sock.sendall(payload)
            except OSError:
                self.dead = True
                return False
        try:
            self.ack_q.get(timeout=timeout)
            return True
        except queue.Empty:
            return False

    def poll(self):
        try:
            return self.data_q.get_nowait()
        except queue.Empty:
            return None

    def close(self):
        self.dead = True
        try:
            if self.sock:
                self.sock.close()
        except Exception:
            pass
        self.sock = None
        for p in (self.fwd, self.agent):
            try:
                if p:
                    p.kill()
            except Exception:
                pass


def event(msg):
    """把链路事件写进日志，便于事后判断"为什么没同步"。"""
    ts = time.strftime('%H:%M:%S')
    line = '%s --  %s' % (ts, msg)
    print(line, flush=True)
    try:
        with open(LOG, 'a', encoding='utf-8') as fh:
            fh.write(line + '\n')
    except OSError:
        pass


def run(duration=None):
    existing = _read_pid()
    if existing and existing != os.getpid() and _proc_alive(existing):
        event('已有实例在运行（PID %d），本次退出' % existing)
        return 0
    link = Link(verbose=False)
    attempt = 0
    # 连接失败不退出：笔记本睡着/没开机是常态，起来后自动接上
    while True:
        if link.connect():
            break
        attempt += 1
        if attempt == 1 or attempt % 6 == 0:
            event('连接失败（%s 不可达），自动重试中' % HOST)
        if duration:
            return 1
        time.sleep(10)
    event('已连接 %s（本地端口 %d）' % (HOST, link.local_port))
    try:
        with open(PID_FILE, 'w', encoding='ascii') as fh:
            fh.write(str(os.getpid()))
    except OSError:
        pass
    local = get_clip_text() or ''
    pending = local if local and len(local) <= MAXLEN else None
    tries = 0
    t0 = time.time()
    try:
        while True:
            if duration and time.time() - t0 >= duration:
                break
            try:
                cur = get_clip_text()
                if cur is not None and cur != local:
                    local = cur
                    if cur and len(cur) <= MAXLEN:
                        pending, tries = cur, 0
                if pending and tries < 5:
                    if link.send_up(pending):
                        log('\u2191', pending)
                        pending = None
                    else:
                        tries += 1
                msg = link.poll()
                while msg is not None:
                    if msg and msg != local and len(msg) <= MAXLEN:
                        if set_clip_text(msg):
                            local = msg
                            log('\u2193', msg)
                    msg = link.poll()
            except Exception:
                event('循环异常：' + traceback.format_exc(limit=2).replace('\n', ' | ')[:300])
                link.close()
                time.sleep(3)
                if not link.connect():
                    event('重连失败，10 秒后重试')
                    time.sleep(10)
                pending, tries = local, 0
                continue
            if link.dead:
                event('通道断开，重连')
                if link.reconnect():
                    # 重连后由远端先报当前剪贴板，本机不再盲目回推
                    pending, tries = None, 0
                    event('已重连')
                else:
                    event('重连失败，10 秒后重试')
                    time.sleep(10)
                continue
            time.sleep(0.1)
    except KeyboardInterrupt:
        print('\n已停止', flush=True)
    finally:
        link.close()
        event('已退出')
        if _read_pid() == os.getpid():
            try:
                os.remove(PID_FILE)
            except OSError:
                pass
    return 0


def oneshot(ps_text, timeout=40):
    p = subprocess.run(ssh_cmd(ps_text), capture_output=True, timeout=timeout,
                       creationflags=CREATE_NO_WINDOW)
    return p.stdout.decode('utf-8', 'replace').strip()


def remote_text():
    out = oneshot('$c = Get-Clipboard -Raw; if ($null -eq $c) { "" } else '
                  '{ [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($c)) }')
    if not out:
        return ''
    try:
        return base64.b64decode(out).decode('utf-8', 'replace')
    except Exception:
        return ''


def push(text):
    oneshot('Set-Clipboard -Value ([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String("%s")))'
            % base64.b64encode(text.encode('utf-8')).decode('ascii'))
    back = remote_text()
    if back == text:
        print('已推送，远端校验一致（%d 字）' % len(text))
        return 0
    print('推送后远端内容不一致：%r' % (back[:80] if back else back))
    return 1


def pull():
    txt = remote_text()
    if set_clip_text(txt):
        print('已拉取到本机剪贴板（%d 字）：%s' % (len(txt), txt[:60].replace('\n', ' ')))
        return 0
    print('写入本机剪贴板失败')
    return 1


def selftest():
    a = 'CLIPSYNC-UP-%d' % int(time.time())
    rc = push(a)
    b = 'CLIPSYNC-DOWN-%d' % int(time.time())
    oneshot('Set-Clipboard -Value "%s"' % b)
    if remote_text() != b:
        print('远端写入失败')
        return 1
    if not set_clip_text(b) or get_clip_text() != b:
        print('本机写入失败')
        return 1
    print('本机写入 OK：%s' % b)
    return rc


PID_FILE = os.path.join(HERE, 'sync.pid')


def _proc_alive(pid):
    if not pid:
        return False
    h = _k32.OpenProcess(0x00100000, False, int(pid))
    if not h:
        return False
    _k32.CloseHandle(h)
    return True


def _read_pid():
    try:
        with open(PID_FILE, 'r', encoding='ascii') as fh:
            return int(fh.read().strip())
    except (OSError, ValueError):
        return 0


def start_bg():
    pid = _read_pid()
    if _proc_alive(pid):
        print('已在运行（PID %d）' % pid)
        return 0
    exe = sys.executable
    pw = os.path.join(os.path.dirname(exe), 'pythonw.exe')
    if os.path.exists(pw):
        exe = pw
    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    p = subprocess.Popen([exe, os.path.abspath(__file__), 'run'],
                         creationflags=flags, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                         close_fds=True, cwd=HERE)
    with open(PID_FILE, 'w', encoding='ascii') as fh:
        fh.write(str(p.pid))
    time.sleep(2.5)
    if _proc_alive(p.pid):
        print('已后台启动（PID %d），日志：%s' % (p.pid, LOG))
        return 0
    print('启动失败，用 run 前台跑一次看输出')
    return 1


def stop_bg():
    pid = _read_pid()
    if not _proc_alive(pid):
        print('未在运行')
        return 0
    subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
    try:
        os.remove(PID_FILE)
    except OSError:
        pass
    print('已停止（PID %d）' % pid)
    return 0


def show_status():
    pid = _read_pid()
    if _proc_alive(pid):
        print('运行中（PID %d）' % pid)
    else:
        print('未运行')
    if os.path.exists(LOG):
        with open(LOG, 'r', encoding='utf-8', errors='replace') as fh:
            lines = fh.read().splitlines()[-8:]
        print('最近日志：')
        for ln in lines:
            print('  ' + ln)
    return 0


def main():
    ap = argparse.ArgumentParser(description='本机 <-> 笔记本 双向剪贴板同步')
    ap.add_argument('action', nargs='?', default='run',
                    choices=['run', 'start', 'stop', 'status', 'push', 'pull', 'selftest'])
    ap.add_argument('text', nargs='?')
    ap.add_argument('--duration', type=float)
    a = ap.parse_args()
    if a.action == 'run':
        sys.exit(run(a.duration))
    if a.action == 'start':
        sys.exit(start_bg())
    if a.action == 'stop':
        sys.exit(stop_bg())
    if a.action == 'status':
        sys.exit(show_status())
    if a.action == 'push':
        if not a.text:
            ap.error('push 需要文本参数')
        sys.exit(push(a.text))
    if a.action == 'pull':
        sys.exit(pull())
    sys.exit(selftest())


if __name__ == '__main__':
    main()
