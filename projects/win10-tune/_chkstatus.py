# -*- coding: utf-8 -*-
"""试 chkstatus 等接口，看能不能程序化拿到 AC 名称/接入信息（wlanacname / wlanacip）"""
import json
import re
import socket
import subprocess
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
ACC = '<学号>'
PWD = '<REDACTED>'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
ACRE = r'CCLGXYW[\w\-]*'


def myip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(2)
    try:
        s.connect((HOST, 80))
        return s.getsockname()[0]
    except Exception:
        return ''
    finally:
        s.close()


def mymac():
    try:
        p = subprocess.run(['getmac', '/v', '/fo', 'csv'], capture_output=True, timeout=15)
        for line in p.stdout.decode('gbk', 'replace').splitlines():
            f = [x.strip('"') for x in line.split('","')]
            if len(f) >= 3 and f[0].upper().startswith('WLAN') and re.match(r'^[0-9A-Fa-f-]{17}$', f[2]):
                return f[2].replace('-', '').upper()
    except Exception:
        pass
    return ''


def ip2int(ip):
    try:
        p = [int(x) for x in ip.split('.')]
        return str(p[0] * 16777216 + p[1] * 65536 + p[2] * 256 + p[3])
    except Exception:
        return ''


IP = myip()
MAC = mymac()
print('本机 IP %s (%s)  MAC %s' % (IP, ip2int(IP), MAC))
print()

CASES = [
    ('/drcom/chkstatus 十进制IP',
     'http://%s/drcom/chkstatus?callback=dr1003&jsVersion=4.X&wlan_user_ip=%s&wlan_user_mac=%s&user_account=%s&user_password=%s'
     % (HOST, ip2int(IP), MAC, ACC, PWD)),
    ('/drcom/chkstatus 点分IP',
     'http://%s/drcom/chkstatus?callback=dr1003&jsVersion=4.X&wlan_user_ip=%s&wlan_user_mac=%s&user_account=%s&user_password=%s'
     % (HOST, IP, MAC, ACC, PWD)),
    ('/eportal/chkstatus',
     'http://%s/eportal/chkstatus?callback=dr1003&jsVersion=4.X&wlan_user_ip=%s&wlan_user_mac=%s' % (HOST, IP, MAC)),
    ('/drcom/chkstatus 只带 callback',
     'http://%s/drcom/chkstatus?callback=dr1003&jsVersion=4.X' % HOST),
    ('/drcom/login 带 callback（看返回结构）',
     'http://%s/drcom/login?callback=dr1003&DDDDD=%s&upass=%s&0MKKey=123456' % (HOST, ACC, PWD)),
]

for name, url in CASES:
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Connection': 'close',
                                               'Referer': 'http://%s/' % HOST})
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            raw = r.read()
            t = raw.decode('gbk', 'replace')
            st = r.status
    except Exception as e:
        print('=' * 72)
        print('%s\n   ERR %s' % (name, e))
        continue
    print('=' * 72)
    print('%s\n   HTTP %s  %d 字节' % (name, st, len(raw)))
    m = re.search(ACRE, t)
    print('   里面有没有 AC 名:', m.group(0) if m else '没有')
    for k in ('wlanacname', 'wlan_ac_name', 'acname', 'nasname', 'sysname', 'wlanacip', 'vlan'):
        mm = re.search(k + r'["\']?\s*[:=]\s*["\']?([^"\',;&}]{0,50})', t, re.I)
        if mm:
            print('      命中 %-14s %s' % (k, mm.group(1)))
    print('   正文前 400 字:', t[:400].replace('\n', ' '))
    print()
