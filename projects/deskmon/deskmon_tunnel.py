# -*- coding: utf-8 -*-
"""
保持一条 SSH 反向隧道：笔记本的 127.0.0.1:8777  ->  台式机的 127.0.0.1:8777

为什么用反向隧道而不是直接开端口：
    实测笔记本 -> 台式机 的入站 TCP 被防火墙丢弃（SYN 无响应）。
    反向隧道是从台式机「主动连出去」到笔记本的 sshd，所以不碰任何防火墙，
    也不需要管理员权限。断了会自动重连。
"""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
KH = os.path.join(HERE, '_keys', 'known_hosts')
HOST = 'SKDD@192.168.5.184'
PORT = int(os.environ.get('DESKMON_PORT', '8777'))
LOG = os.path.join(HERE, '_logs', 'tunnel.log')

SSH = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH', 'ssh.exe')


def log(msg):
    line = '[%s] %s' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg)
    try:
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        # 用 GBK 写：这个日志文件同时被 .cmd 的重定向追加（控制台是 CP936），
        # 统一成 GBK 才不会出现两种编码混在一份文件里。
        with open(LOG, 'a', encoding='gbk', errors='replace') as f:
            f.write(line + '\n')
    except Exception:
        pass
    print(line, flush=True)


def main():
    if not os.path.exists(KEY):
        log('私钥不存在: ' + KEY)
        return 2
    cmd = [SSH, '-i', KEY,
           '-o', 'BatchMode=yes',
           '-o', 'StrictHostKeyChecking=no',
           '-o', 'UserKnownHostsFile=' + KH,
           '-o', 'ServerAliveInterval=20',
           '-o', 'ServerAliveCountMax=3',
           '-o', 'ExitOnForwardFailure=yes',
           '-o', 'ConnectTimeout=10',
           '-N', '-R', '127.0.0.1:%d:127.0.0.1:%d' % (PORT, PORT), HOST]
    log('隧道启动: 笔记本 127.0.0.1:%d -> 台式机 127.0.0.1:%d' % (PORT, PORT))
    fails = 0
    while True:
        t0 = time.time()
        try:
            r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            err = (r.stderr or b'').decode('gbk', 'replace').strip()
            log('ssh 退出 rc=%s %s（存活 %.0f 秒）' % (r.returncode, err[:200], time.time() - t0))
        except Exception as e:
            log('ssh 异常: %r' % (e,))
        fails += 1
        time.sleep(min(60, 5 * fails))
    return 0


if __name__ == '__main__':
    sys.exit(main())
