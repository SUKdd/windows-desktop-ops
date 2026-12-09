# -*- coding: utf-8 -*-
"""
有线口认证测试：把请求**绑定到有线网卡的源 IP** 发出去，验证"有线这条路能不能登"。

为什么要专门绑源 IP：
    这台机器 WLAN 和以太网同时在线时，默认路由走 WLAN，不绑源 IP 的请求会从无线出去，
    测的就不是有线口了。

用法（笔记本上有线口拿到地址之后）：
    & "C:\\Program Files\\Python312\\python.exe" "C:\\更新改造\\win10-tune\\_campus_wired_test.py"
"""
import http.client
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.parse

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
ACCOUNT= <REDACTED>'
PASSWORD = '<REDACTED>'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def adapters():
    """[{'name','ip','mac'}] 只取拿到正常 IPv4 的网卡"""
    out = []
    try:
        p = subprocess.run(['ipconfig'], capture_output=True, timeout=20)
        text = p.stdout.decode('gbk', 'replace')
    except Exception as e:
        print('ipconfig 失败:', e)
        return out
    cur = ''
    for line in text.splitlines():
        if '适配器' in line and ':' in line:
            cur = line.split(':', 1)[0].replace('适配器', '').strip()
        m = re.search(r'IPv4[^:]*:\s*([0-9.]+)', line)
        if m and cur:
            ip = m.group(1)
            if ip.startswith('169.254.') or ip.startswith('127.'):
                continue
            out.append({'name': cur, 'ip': ip, 'mac': ''})
    # 补 MAC
    try:
        g = subprocess.run(['getmac', '/v', '/fo', 'csv'], capture_output=True, timeout=15)
        for line in g.stdout.decode('gbk', 'replace').splitlines():
            f = [x.strip('"') for x in line.split('","')]
            if len(f) >= 3:
                for a in out:
                    if a['name'] and a['name'] in f[0] and re.match(r'^[0-9A-Fa-f-]{17}$', f[2]):
                        a['mac'] = f[2].replace('-', '').upper()
    except Exception:
        pass
    return out


def ip2int(ip):
    p = [int(x) for x in ip.split('.')]
    return str(p[0] * 16777216 + p[1] * 65536 + p[2] * 256 + p[3])


def call(method, path, src, params=None, timeout=8):
    """绑定源 IP 发请求"""
    conn = http.client.HTTPConnection(HOST, 80, timeout=timeout, source_address=(src, 0))
    t0 = time.time()
    try:
        if method == 'POST':
            body = urllib.parse.urlencode(params or {}).encode()
            conn.request('POST', path, body=body, headers={
                'User-Agent': UA, 'Content-Type': 'application/x-www-form-urlencoded',
                'Referer': 'http://%s/' % HOST, 'Connection': 'close'})
        else:
            conn.request('GET', path, headers={'User-Agent': UA,
                                               'Referer': 'http://%s/' % HOST,
                                               'Connection': 'close'})
        r = conn.getresponse()
        raw = r.read()
        return r.status, raw.decode('gbk', 'replace'), int((time.time() - t0) * 1000)
    except Exception as e:
        return 0, '', int((time.time() - t0) * 1000)
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main():
    ads = adapters()
    print('=== 本机带正常 IPv4 的网卡 ===')
    for a in ads:
        print('   %-16s %-16s %s' % (a['name'], a['ip'], a['mac']))
    wired = None
    for a in ads:
        if '以太网' in a['name'] or 'Ethernet' in a['name'] or a['name'].upper() == '以太网':
            wired = a
    if not wired:
        print()
        print('!! 有线口没有拿到 IPv4 —— 网线没插，或者插了但没拿到地址（可能需要先认证）。')
        print('   插上网线后重跑本脚本。')
        return 1

    src = wired['ip']
    print()
    print('=== 用有线口 %s (%s) 发请求 ===' % (src, wired['mac']))
    print('   源 IP 十进制: %s' % ip2int(src))
    print()

    st, home, ms = call('GET', '/', src)
    uid = (re.search(r"uid\s*=\s*'([^']*)'", home) or [None, ''])[1] if home else ''
    vlan = (re.search(r'vlanid\s*=\s*"?([^";]*)', home) or [None, ''])[1] if home else ''
    v4 = (re.search(r"v4ip\s*=\s*'([^']*)'", home) or [None, ''])[1] if home else ''
    print('1) GET /  HTTP %s  %d ms' % (st, ms))
    print('   有线口的 uid  = %r  → %s' % (uid, '已在线' if uid.strip() else '未登录'))
    print('   v4ip = %r   vlanid = %r' % (v4, vlan))
    print()

    print('2) POST /drcom/login（经典表单，从有线口出去）')
    st, body, ms = call('POST', '/drcom/login', src, {
        'DDDDD': ACCOUNT, 'upass': PASSWORD, '0MKKey': 123456,
        'R1': '0', 'R2': '', 'R3': '0', 'R6': '0', 'para': '00', 'v6ip': ''})
    page = re.search(r'Dr\.COMWebLoginID_(\d)\.htm', body)
    msga = re.search(r"msga\s*=\s*'([^']*)'", body)
    print('   HTTP %s  %d ms' % (st, ms))
    print('   结果页 = Dr.COMWebLoginID_%s.htm' % (page.group(1) if page else '?'))
    print('   msga   = %r' % (msga.group(1) if msga else ''))
    print()

    time.sleep(2)
    st, home2, ms = call('GET', '/', src)
    uid2 = (re.search(r"uid\s*=\s*'([^']*)'", home2) or [None, ''])[1] if home2 else ''
    print('3) 复查：uid = %r  → %s' % (uid2, '★ 有线口已在线' if uid2.strip() else '仍未登录'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
