# -*- coding: utf-8 -*-
"""
第二轮：把登录方式逐个变体试一遍，看能不能绕过那条 VLANID 拒绝。

第一轮已经确认（笔记本，校园无线 CMCC-DHn4）：
    经典 /drcom/login 被拒 -> msga = "[01], 本帐号只能在指定VLANID使用(4095.4095)"
这一轮试：不同运营商后缀 / 801 上的 ACSetting 登录 / JSONP 登录 / 带 MAC。
每个变体之间停 1.2 秒，成功就停。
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
            return {'status': resp.status, 'raw': resp.read(), 'ms': int((time.time() - t0) * 1000)}
    except Exception as e:
        return {'status': 0, 'raw': b'', 'err': '%s: %s' % (type(e).__name__, e),
                'ms': int((time.time() - t0) * 1000)}


def txt(r):
    return r['raw'].decode('gbk', 'replace') if r['raw'] else ''


def verdict(s):
    """从返回里挑出判定用的关键字段"""
    page = re.search(r'Dr\.COMWebLoginID_(\d)\.htm', s)
    msga = re.search(r"msga\s*=\s*'([^']*)'", s)
    j = re.search(r'(?:jsonpReturn|dr\d+)\((\{.*?\})\)', s, re.S)
    out = []
    if page:
        out.append('结果页=_%s %s' % (page.group(1),
                   {'0': '(登录页)', '1': '(注销页)', '2': '(信息/失败页)', '3': '(成功页)'}.get(page.group(1), '')))
    if msga:
        out.append('msga=%r' % msga.group(1))
    if j:
        out.append('jsonp=%s' % j.group(1)[:200])
    if not out:
        out.append('(没识别出判定字段) 前 200 字: %r' % s[:200])
    return ' | '.join(out)


def probe(title, url, data=None):
    r = req(url, data=data, referer='http://%s/' % HOST)
    print('-' * 72)
    print('[%s]' % title)
    print('    HTTP %s | %d ms%s' % (r['status'], r['ms'], ' | ' + r['err'] if r.get('err') else ''))
    s = txt(r)
    print('    判定: %s' % verdict(s))
    return s


def online():
    s = txt(req('http://%s/' % HOST))
    m = re.search(r"uid\s*=\s*'([^']*)'", s)
    return (m.group(1).strip() if m else ''), s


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


def wifi_mac():
    try:
        p = subprocess.run(['getmac', '/v', '/fo', 'csv'], capture_output=True, timeout=15)
        for line in p.stdout.decode('gbk', 'replace').splitlines():
            f = [x.strip('"') for x in line.split('","')]
            if len(f) >= 3 and f[0].upper().startswith('WLAN') and re.match(r'^[0-9A-Fa-f]{2}(-[0-9A-Fa-f]{2}){5}$', f[2]):
                return f[2].replace('-', '').upper()
    except Exception:
        pass
    return ''


def main():
    ip = local_ip()
    mac = wifi_mac()
    print('本机 IP %s (%s)  无线 MAC %s' % (ip, ip2int(ip), mac))
    print()

    print('=== 0. 网络环境 ===')
    try:
        p = subprocess.run(['ipconfig', '/all'], capture_output=True, timeout=20)
        t = p.stdout.decode('gbk', 'replace')
        cur = None
        for line in t.splitlines():
            if '适配器' in line:
                cur = line.strip()
            if cur and cur.startswith('无线局域网适配器 WLAN'):
                if any(k in line for k in ('默认网关', 'DHCP 服务器', 'DNS 服务器', 'IPv4', '描述', '物理地址')):
                    print('   ' + line.strip())
    except Exception as e:
        print('   ipconfig 失败:', e)
    print()

    uid, _ = online()
    print('=== 当前状态: %s ===' % ('已登录 ' + uid if uid else '未登录'))

    tries = [
        ('经典 drcom｜无后缀', 'http://%s/drcom/login' % HOST, ACCOUNT),
        ('经典 drcom｜@cmcc（移动）', 'http://%s/drcom/login' % HOST, ACCOUNT + '@cmcc'),
        ('经典 drcom｜@yd（移动）', 'http://%s/drcom/login' % HOST, ACCOUNT + '@yd'),
        ('801 ACSetting 登录｜无后缀', 'http://%s:801/eportal/?c=ACSetting&a=Login' % HOST, ACCOUNT),
    ]
    for title, url, acct in tries:
        f = {'DDDDD': acct, 'upass': PASSWORD, '0MKKey': 123456,
             'R1': '0', 'R2': '', 'R3': '0', 'R6': '0', 'para': '00', 'v6ip': ''}
        probe(title + '  账号=' + acct, url, f)
        time.sleep(1.2)
        u, _ = online()
        if u:
            print('>>> 登录成功！uid=%s' % u)
            return

    # JSONP（需要十进制 IP + MAC）
    q = {'callback': 'dr1003', 'login_method': '1', 'user_account': ACCOUNT,
         'user_password': PASSWORD, 'wlan_user_ip': ip2int(ip), 'wlan_user_ipv6': '',
         'wlan_user_mac': mac, 'wlan_ac_ip': '', 'wlan_ac_name': '', 'jsVersion': '4.1',
         'terminal_type': '1', 'lang': 'zh-cn', 'v': '1234'}
    probe('801 JSONP /eportal/portal/login（带 IP+MAC）',
          'http://%s:801/eportal/portal/login?%s' % (HOST, urllib.parse.urlencode(q)))
    time.sleep(1.2)

    # 无感知（wlan_user_ip 传点分）
    q2 = {'callback': 'dr1003', 'user_account': ACCOUNT, 'wlan_user_ip': ip,
          'wlan_user_mac': mac, 'jsVersion': '4.X'}
    probe('801 无感知 /eportal/portal/perceive（IP 传点分）',
          'http://%s:801/eportal/portal/perceive?%s' % (HOST, urllib.parse.urlencode(q2)))
    time.sleep(1.2)

    u, _ = online()
    print()
    print('=== 最终状态: %s ===' % ('已登录 ' + u if u else '仍未登录'))


if __name__ == '__main__':
    main()
