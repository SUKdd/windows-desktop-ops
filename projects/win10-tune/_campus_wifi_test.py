# -*- coding: utf-8 -*-
"""
在笔记本（校园无线 CMCC-DHn4，10.50.73.217）上测校园网认证。

为什么在这台机器上测：
  - 它连的是无线，和手机走的同一条路（手机上 Dr.COM 表单被 AC 拒了）；
  - 它是 Windows + Python，能把 AC 返回的 GBK 页面正确解码 —— 手机上中文是乱码，
    这里可以直接看到 AC 到底说了什么。

只做四件事：报本机地址 / 读首页状态 / 读在线会话 / 发一次 Dr.COM 表单登录。
"""
import re
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

HOST = '172.16.30.98'
ACCOUNT= <REDACTED>'
PASSWORD = '<REDACTED>'
SUFFIX = ''
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def req(url, data=None, timeout=8, referer=None):
    h = {'User-Agent': UA, 'Accept': '*/*', 'Connection': 'close'}
    if referer:
        h['Referer'] = referer
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        h['Content-Type'] = 'application/x-www-form-urlencoded'
    r = urllib.request.Request(url, data=body, headers=h)
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            raw = resp.read()
            return {'status': resp.status, 'raw': raw, 'ms': int((time.time() - t0) * 1000)}
    except Exception as e:
        return {'status': 0, 'raw': b'', 'err': '%s: %s' % (type(e).__name__, e),
                'ms': int((time.time() - t0) * 1000)}


def show(title, r, limit=3000):
    print('=' * 72)
    print('%s | HTTP %s | %d ms%s' % (title, r['status'], r['ms'],
                                      '' if not r.get('err') else ' | ' + r['err']))
    txt = r['raw'].decode('gbk', 'replace') if r['raw'] else ''
    if txt:
        print(txt[:limit])
    else:
        print('(空)')
    return txt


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


def macs():
    out = []
    try:
        p = subprocess.run(['getmac', '/v', '/fo', 'csv'], capture_output=True, timeout=15)
        t = p.stdout.decode('gbk', 'replace')
        for line in t.splitlines():
            f = [x.strip('"') for x in line.split('","')]
            if len(f) >= 3 and re.match(r'^[0-9A-Fa-f]{2}(-[0-9A-Fa-f]{2}){5}$', f[2]):
                out.append((f[0], f[1], f[2].replace('-', '').upper()))
    except Exception as e:
        out.append(('ERR', str(e), ''))
    return out


def main():
    ip = local_ip()
    print('本机出口 IP  : %s' % ip)
    print('IP 十进制    : %s' % ip2int(ip))
    print('适配器 / MAC :')
    for a in macs():
        print('   %-22s %-46s %s' % (a[0], a[1][:46], a[2]))
    print()

    # 1. 首页状态（有没有登录）
    home = show('1. GET http://%s/  （看 uid 是否非空）' % HOST, req('http://%s/' % HOST), 1800)
    m = re.search(r"uid\s*=\s*'([^']*)'", home)
    uid = m.group(1).strip() if m else ''
    print('>>> 首页 uid = %r  →  %s' % (uid, '已登录' if uid else '未登录'))
    for k in ('v4ip', 'lip', 'NID', 'stime', 'time', 'flow'):
        mm = re.search(k + r"\s*=\s*'([^']*)'", home)
        if mm:
            print('    %-6s = %s' % (k, mm.group(1)))
    print()

    # 2. 该账号的在线会话
    q = {
        'user_account': ACCOUNT + SUFFIX, 'user_password': PASSWORD,
        'wlan_user_mac': '', 'wlan_user_ip': ip2int(ip), 'curr_user_ip': ip2int(ip),
        'jsVersion': '4.X',
    }
    s = show('2. GET :801 /eportal/portal/online_list  （该账号现有几条会话）',
             req('http://%s:801/eportal/portal/online_list?%s' % (HOST, urllib.parse.urlencode(q)), timeout=8))
    mj = re.search(r'(?:jsonpReturn|dr\d+)\((\{.*\})\)', s, re.S)
    if mj:
        print('>>> 会话列表解析：')
        print('   ', mj.group(1)[:1200])
    print()

    # 3. Dr.COM 表单登录（手机上就是这一步被拒）
    fields = {
        'DDDDD': ACCOUNT + SUFFIX, 'upass': PASSWORD, '0MKKey': 123456,
        'R1': '0', 'R2': '', 'R3': '0', 'R6': '0', 'para': '00', 'v6ip': '',
    }
    lg = show('3. POST http://%s/drcom/login  （经典 Dr.COM 表单）' % HOST,
              req('http://%s/drcom/login' % HOST, data=fields, referer='http://%s/' % HOST), 3000)
    mk = re.search(r'Dr\.COMWebLoginID_(\d)\.htm', lg)
    print('>>> 结果页标记 : %s' % (('Dr.COMWebLoginID_%s.htm' % mk.group(1)) if mk else '无'))
    msga = re.search(r"msga\s*=\s*'([^']*)'", lg)
    print('>>> msga       : %r' % (msga.group(1) if msga else ''))
    print()

    # 4. 再读一次首页确认
    time.sleep(2)
    home2 = show('4. GET / 复查状态', req('http://%s/' % HOST), 1200)
    m2 = re.search(r"uid\s*=\s*'([^']*)'", home2)
    print('>>> 复查 uid = %r  →  %s' % ((m2.group(1) if m2 else ''), '已登录' if (m2 and m2.group(1).strip()) else '仍未登录'))


if __name__ == '__main__':
    main()
