# -*- coding: utf-8 -*-
"""
只读快照：把笔记本当前的网络状态 + 门户返回 + 账号在线会话全部抓下来，
跟"登录被拒"时的基线逐项对比，反推到底改动在哪。
"""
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


def run(args):
    try:
        p = subprocess.run(args, capture_output=True, timeout=25)
        return p.stdout.decode('gbk', 'replace')
    except Exception as e:
        return 'ERR %s' % e


print('=' * 74)
print('【1】所有网卡')
print('=' * 74)
t = run(['ipconfig', '/all'])
cur = ''
for line in t.splitlines():
    s = line.rstrip()
    if '适配器' in s and s.strip().endswith(':'):
        cur = s.strip()
        print('\n--- %s' % cur)
    elif cur and any(k in s for k in ('描述', '物理地址', 'IPv4', '默认网关', 'DHCP 服务器',
                                      'DHCP 已启用', '媒体状态', '子网掩码', 'DNS 服务器')):
        print('     ' + s.strip())

print()
print('=' * 74)
print('【2】无线接口')
print('=' * 74)
t = run(['netsh', 'wlan', 'show', 'interfaces'])
for line in t.splitlines():
    if line.strip():
        print('   ' + line.rstrip())

print()
print('=' * 74)
print('【3】默认路由（走哪张网卡出去）')
print('=' * 74)
t = run(['route', 'print', '-4'])
show = False
for line in t.splitlines():
    if 'Active Routes' in line or '活动路由' in line:
        show = True
    if show and line.strip():
        print('   ' + line.rstrip())
    if show and ('0.0.0.0' in line) and line.strip().endswith('0.0.0.0'):
        pass

print()
print('=' * 74)
print('【4】网卡类注册表里有没有被人为设过 NetworkAddress（=改过 MAC）')
print('=' * 74)
ps = ("Get-ChildItem 'HKLM:\\SYSTEM\\CurrentControlSet\\Control\\Class\\"
      "{4d36e972-e325-11ce-bfc1-08002be10318}' -EA SilentlyContinue | ForEach-Object { "
      "$p = Get-ItemProperty $_.PSPath -EA SilentlyContinue; "
      "if ($p.DriverDesc) { $_.PSChildName + ' | ' + $p.DriverDesc + ' | NetworkAddress=' + "
      "[string]$p.NetworkAddress } }")
t = run(['powershell', '-NoProfile', '-Command', ps])
for line in t.splitlines():
    if line.strip():
        print('   ' + line.rstrip())

print()
print('=' * 74)
print('【5】门户首页返回（对比失败时的 vlanid / ss* / eport / aolno）')
print('=' * 74)
try:
    req = urllib.request.Request('http://%s/' % HOST,
                                 headers={'User-Agent': UA, 'Connection': 'close'})
    html = urllib.request.urlopen(req, timeout=10).read().decode('gbk', 'replace')
    m = re.search(r"uid\s*=\s*'([^']*)'", html)
    print('   uid = %r  →  %s' % ((m.group(1) if m else ''), '★ 已在线' if (m and m.group(1).strip()) else '未登录'))
    page = re.search(r'Dr\.COMWebLoginID_(\d)\.htm', html)
    print('   页面 = Dr.COMWebLoginID_%s.htm' % (page.group(1) if page else '?'))
    for k in ('vlanid', 'AC', 'ss1', 'ss2', 'ss3', 'ss4', 'ss5', 'ss6',
              'eport', 'eclass', 'aolno', 'v46ip', 'mip', 'zxopt', 'vid'):
        mm = re.search(r'\b' + k + r'\s*=\s*[^;]{0,60}', html)
        if mm:
            print('   %-8s %s' % (k, mm.group(0).strip()))
except Exception as e:
    print('   取首页失败:', e)

print()
print('=' * 74)
print('【6】这个账号当前的在线会话（看本机是不是也在里面、MAC 是多少）')
print('=' * 74)
try:
    q = urllib.parse.urlencode({'user_account': ACC, 'user_password': PWD,
                                'wlan_user_mac': '', 'wlan_user_ip': '',
                                'curr_user_ip': '', 'jsVersion': '4.X'})
    req = urllib.request.Request('http://%s:801/eportal/portal/online_list?%s' % (HOST, q),
                                 headers={'User-Agent': UA, 'Connection': 'close'})
    raw = urllib.request.urlopen(req, timeout=10).read().decode('gbk', 'replace')
    m = re.search(r'(\{.*\})', raw, re.S)
    j = json.loads(m.group(1)) if m else {}
    print('   total =', j.get('total'))
    for x in (j.get('list') or []):
        print('   %-16s %-14s 上线=%s 时长=%ss' % (x.get('online_ip'), x.get('online_mac'),
                                                x.get('online_time'), x.get('time_long')))
except Exception as e:
    print('   查会话失败:', e)

print()
print('=' * 74)
print('【7】本机 IP / 到门户第一跳')
print('=' * 74)
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.settimeout(2)
try:
    s.connect((HOST, 80))
    print('   默认路由出口 IP:', s.getsockname()[0])
except Exception as e:
    print('   ', e)
finally:
    s.close()
t = run(['tracert', '-d', '-h', '3', '-w', '800', HOST])
for line in t.splitlines():
    if line.strip():
        print('   ' + line.rstrip())
