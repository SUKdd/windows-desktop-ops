# -*- coding: utf-8 -*-
"""只看不改：报本机地址/SSID/MAC + 这个账号当前在线几台设备。"""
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

# 本机
try:
    p = subprocess.run(['netsh', 'wlan', 'show', 'interfaces'], capture_output=True, timeout=15)
    t = p.stdout.decode('gbk', 'replace')
    for k in ('SSID', 'BSSID', '信号', '状态', '描述', '物理地址'):
        for line in t.splitlines():
            if line.strip().startswith(k):
                print('  %s' % line.strip())
                break
except Exception as e:
    print('  netsh 失败:', e)

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(2)
try:
    s.connect((HOST, 80))
    ip = s.getsockname()[0]
except Exception:
    ip = ''
finally:
    s.close()
print('  本机出口 IP:', ip)
try:
    p = subprocess.run(['getmac', '/v', '/fo', 'csv'], capture_output=True, timeout=15)
    for line in p.stdout.decode('gbk', 'replace').splitlines():
        if 'WLAN' in line and re.search(r'\d{2}-\d{2}-\d{2}', line):
            print('  无线 MAC:', re.findall(r'\d{2}-\d{2}-\d{2}-\d{2}-\d{2}-\d{2}', line)[0])
            break
except Exception:
    pass

print()
print('=== 这个账号当前的在线设备 ===')
q = urllib.parse.urlencode({'user_account': ACC, 'user_password': PWD,
                            'wlan_user_mac': '', 'wlan_user_ip': '', 'curr_user_ip': '',
                            'jsVersion': '4.X'})
req = urllib.request.Request('http://%s:801/eportal/portal/online_list?%s' % (HOST, q),
                             headers={'User-Agent': UA, 'Connection': 'close'})
raw = urllib.request.urlopen(req, timeout=10).read().decode('gbk', 'replace')
m = re.search(r'\((.*)\)\s*;?\s*$', raw.strip(), re.S) or re.search(r'(\{.*\})', raw, re.S)
if not m:
    print('  解析失败:', raw[:200])
else:
    try:
        j = json.loads(m.group(1))
    except Exception:
        j = None
    if not j:
        print('  JSON 解析失败:', raw[:300])
    else:
        print('  total =', j.get('total'), '|', j.get('msg'))
        for x in (j.get('list') or []):
            print('   %-16s %-14s %s' % (x.get('online_ip'), x.get('online_mac'), x.get('online_time')))
