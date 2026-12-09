# -*- coding: utf-8 -*-
"""
只读取证：找 15:05–15:10 之间这台笔记本上发生了什么（用户"手动尝试"成功）。
  · 浏览器历史（Edge/Chrome/IE）
  · 下载/桌面今天新建的文件
  · 有没有哆点/Dr.COM 客户端在跑
  · 账号当前两条会话的全部字段（对比 nas_ip）
"""
import glob
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')
LOCAL = os.environ.get('LOCALAPPDATA', '')
ROAM = os.environ.get('APPDATA', '')
USER = os.environ.get('USERPROFILE', '')

print('=' * 74)
print('【1】浏览器历史（最近 40 条，含 172.16.30.98 / cust.edu.cn）')
print('=' * 74)
dbs = []
for pat in (LOCAL + r'\Microsoft\Edge\User Data\*\History',
            LOCAL + r'\Google\Chrome\User Data\*\History',
            ROAM + r'\Mozilla\Firefox\Profiles\*\places.sqlite'):
    dbs += glob.glob(pat)
print('   找到历史库:', dbs if dbs else '(无)')
tmp = tempfile.gettempdir()
for db in dbs:
    dst = os.path.join(tmp, 'hist_' + os.path.basename(os.path.dirname(db)) + '.db')
    try:
        shutil.copy2(db, dst)
        con = sqlite3.connect(dst)
        rows = con.execute("SELECT url, title, last_visit_time FROM urls "
                           "ORDER BY last_visit_time DESC LIMIT 40").fetchall()
        print('\n   --- %s ---' % db)
        for u, t, ts in rows:
            when = ''
            try:
                if ts > 1e16:      # Chromium: 微秒 since 1601
                    import datetime
                    when = (datetime.datetime(1601, 1, 1) +
                            datetime.timedelta(microseconds=ts)).strftime('%m-%d %H:%M:%S')
                else:
                    import datetime
                    when = datetime.datetime.fromtimestamp(ts / 1e6).strftime('%m-%d %H:%M:%S')
            except Exception:
                pass
            mark = ' ★' if ('172.16.30.98' in u or 'cust.edu.cn' in u) else ''
            print('   %s  %s%s' % (when, u[:96], mark))
            if t:
                print('              %s' % t[:80])
        con.close()
    except Exception as e:
        print('   读 %s 失败: %s' % (db, e))

print()
print('=' * 74)
print('【2】今天 15:00 之后被创建/改动的文件（桌面、下载、文档）')
print('=' * 74)
import time
cut = time.mktime(time.strptime('2026-09-14 14:55:00', '%Y-%m-%d %H:%M:%S'))
found = 0
for d in (os.path.join(USER, 'Desktop'), os.path.join(USER, 'Downloads'),
          os.path.join(USER, 'Documents'), r'C:\更新改造'):
    try:
        for root, dirs, files in os.walk(d):
            if root.count(os.sep) - d.count(os.sep) > 2:
                dirs[:] = []
            for f in files:
                p = os.path.join(root, f)
                try:
                    if os.path.getmtime(p) > cut:
                        print('   %s  %s' % (time.strftime('%H:%M:%S', time.localtime(os.path.getmtime(p))), p))
                        found += 1
                except Exception:
                    pass
    except Exception:
        pass
if not found:
    print('   （没有）')

print()
print('=' * 74)
print('【3】有没有调过浏览器/客户端的痕迹：正在跑的进程 + 今天启动过什么')
print('=' * 74)
try:
    p = subprocess.run(['tasklist', '/v', '/fo', 'csv'], capture_output=True, timeout=25)
    t = p.stdout.decode('gbk', 'replace')
    for line in t.splitlines():
        low = line.lower()
        if any(k in low for k in ('msedge', 'chrome', 'iexplore', 'drcom', '哆点', 'duodian',
                                  'portal', 'python', 'aria2', 'curl')):
            f = [x.strip('"') for x in line.split('","')]
            print('   %-24s PID=%-8s 内存=%-12s 标题=%s' % (f[0][:24], f[1], f[4] if len(f) > 4 else '', f[-1][:60]))
except Exception as e:
    print('   tasklist 失败:', e)

print()
print('=' * 74)
print('【4】账号当前两条会话的完整字段（对比 nas_ip / dhcp_host / device_alias）')
print('=' * 74)
q = urllib.parse.urlencode({'user_account': '<学号>', 'user_password': 'dD135200038',
                            'wlan_user_mac': '', 'wlan_user_ip': '', 'curr_user_ip': '',
                            'jsVersion': '4.X'})
req = urllib.request.Request('http://172.16.30.98:801/eportal/portal/online_list?' + q,
                             headers={'User-Agent': 'Mozilla/5.0', 'Connection': 'close'})
raw = urllib.request.urlopen(req, timeout=10).read().decode('gbk', 'replace')
m = re.search(r'(\{.*\})', raw, re.S)
if m:
    for s in (json.loads(m.group(1)).get('list') or []):
        print('   ---')
        for k in sorted(s.keys()):
            print('     %-16s %s' % (k, s[k]))
