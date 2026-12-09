# -*- coding: utf-8 -*-
"""
零风险验证：AC 到底按哪个 MAC 判"这台设备允不允许"。

做法：发同一份经典 Dr.COM 登录表单，但额外带上 wlan_user_mac（分别试
账号绑定的两个 MAC、以及本机真实 MAC），看返回的 msga 变不变。
不改任何网卡设置。
"""
import re
import socket
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
ACCOUNT= <REDACTED>'
PASSWORD = '<REDACTED>'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

BOUND1 = '00E2699D1853'   # 失败页 mac1：本机(台式机)有线网卡
BOUND2 = 'B46E10E0CD39'   # 失败页 mac2：另一台已绑定设备
MINE = '3859F96CCE41'     # 这台笔记本的无线网卡


def post(url, fields, timeout=8):
    h = {'User-Agent': UA, 'Accept': '*/*', 'Connection': 'close',
         'Content-Type': 'application/x-www-form-urlencoded',
         'Referer': 'http://%s/' % HOST}
    req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(), headers=h)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('gbk', 'replace'), int((time.time() - t0) * 1000)
    except Exception as e:
        return 0, '', int((time.time() - t0) * 1000)


def get(url, timeout=8):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Connection': 'close'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode('gbk', 'replace')
    except Exception:
        return ''


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(2)
    try:
        s.connect((HOST, 80))
        return s.getsockname()[0]
    except Exception:
        return ''
    finally:
        s.close()


def ip2int(ip):
    try:
        p = [int(x) for x in ip.split('.')]
        return str(p[0] * 16777216 + p[1] * 65536 + p[2] * 256 + p[3])
    except Exception:
        return ''


def msga_of(s):
    p = re.search(r'Dr\.COMWebLoginID_(\d)\.htm', s)
    m = re.search(r"msga\s*=\s*'([^']*)'", s)
    return 'page=_%s | msga=%r' % (p.group(1) if p else '?', m.group(1) if m else '')


def main():
    ip = local_ip()
    print('本机 IP %s  (十进制 %s)' % (ip, ip2int(ip)))
    print('本机真实无线 MAC: %s' % MINE)
    print('账号已绑定的 MAC : %s / %s' % (BOUND1, BOUND2))
    print()

    cases = [
        ('① 不带 mac（基线）', None),
        ('② 带绑定的 MAC1（台式机那个）', BOUND1),
        ('③ 带绑定的 MAC2（另一台设备）', BOUND2),
        ('④ 带本机真实 MAC', MINE),
    ]
    url = 'http://%s/drcom/login' % HOST
    for label, mac in cases:
        f = {'DDDDD': ACCOUNT, 'upass': PASSWORD, '0MKKey': 123456,
             'R1': '0', 'R2': '', 'R3': '0', 'R6': '0', 'para': '00', 'v6ip': ''}
        if mac:
            f['wlan_user_mac'] = mac
            f['wlan_user_ip'] = ip2int(ip)
        st, body, ms = post(url, f)
        print('-' * 70)
        print('%s  →  HTTP %s  %d ms' % (label, st, ms))
        print('   ' + msga_of(body))
        time.sleep(1.5)

    print()
    print('=== 复查在线状态 ===')
    h = get('http://%s/' % HOST)
    m = re.search(r"uid\s*=\s*'([^']*)'", h)
    print("uid = %r" % (m.group(1) if m else ''))


if __name__ == '__main__':
    main()
