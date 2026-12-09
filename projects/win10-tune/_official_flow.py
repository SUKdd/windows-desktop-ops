# -*- coding: utf-8 -*-
"""
对比三个页面，并试官方登录接口的几个变体：
  A) /a79.htm?wlanuserip=<本机IP>&wlanacname=<AC名>   ← AC 重定向交给客户端的那一页
  B) /a79.htm                                        （不带参数）
  C) /                                               （裸首页）
看 A 里有没有把 wlanuserip / wlanacname / nasip 交给前端，以及登录接口的形状。
"""
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

HOST = '172.16.30.98'
IP = '10.50.73.217'
ACNAME = 'CCLGXYW-D05-ME60-B'
ACC = '<学号>'
PWD = '<REDACTED>'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')

KEYS = ['wlanuserip', 'wlanacname', 'nasip', 'nas_ip', 'DDDDD', 'upass', 'authloginpath',
        'authloginport', 'authloginparam', 'url=drappall', 'ACSetting', 'wlanac',
        'terminalidentity', 'authuserfield', 'authpassfield']


def fetch(url, timeout=10):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Connection': 'close'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode('gbk', 'replace'), dict(r.getheaders())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode('gbk', 'replace'), dict(e.headers)
    except Exception as e:
        return 0, 'ERR %s' % e, {}


def look(tag, url):
    st, body, hdrs = fetch(url)
    print('=' * 74)
    print('%s  %s' % (tag, url))
    print('   HTTP %s  长度 %d  页面标识 %s' % (
        st, len(body), (re.search(r'Dr\.COMWebLoginID_(\d)\.htm', body) or ['?', '?'])[1]))
    for k in KEYS:
        m = re.search(re.escape(k) + r'[^\s;,\'"]{0,80}', body, re.I)
        if m:
            print('   命中 %-16s %s' % (k, m.group(0)[:110]))
    return body


a = look('【A】a79.htm 带参数', 'http://%s/a79.htm?wlanuserip=%s&wlanacname=%s' % (HOST, IP, ACNAME))
b = look('【B】a79.htm 不带参数', 'http://%s/a79.htm' % HOST)
c = look('【C】裸首页 /', 'http://%s/' % HOST)

print()
print('A 与 C 是否相同:', a == c)
print('B 与 C 是否相同:', b == c)
if a != c:
    print()
    print('=== A 里 C 没有的片段（找 wlanuserip/wlanacname 的传递方式）===')
    import difflib
    sm = difflib.SequenceMatcher(None, c, a)
    for tag_, i1, i2, j1, j2 in sm.get_opcodes():
        if tag_ in ('insert', 'replace') and a[j1:j2].strip():
            seg = a[j1:j2].strip()[:300]
            print('   + %s' % seg.replace('\n', ' '))

print()
print('=' * 74)
print('【D】官方登录接口的形状（用 GET 带 wlanuserip/wlanacname/url=drappall）')
print('=' * 74)
q = [('c', 'ACSetting'), ('a', 'Login'), ('url', 'drappall'),
     ('wlanuserip', IP), ('wlanacname', ACNAME),
     ('DDDDD', ACC), ('upass', PWD), ('0MKKey', '123456')]
url = 'http://%s:801/eportal/?%s' % (HOST, urllib.parse.urlencode(q))
st, body, hdrs = fetch(url)
print('GET', url[:150])
print('   HTTP %s 长度 %d' % (st, len(body)))
print('   响应头 Location:', hdrs.get('Location', '(无)'))
print('   响应头 Content-Type:', hdrs.get('Content-Type', '(无)'))
print('   正文前 400 字:', body[:400].replace('\n', ' '))

print()
q2 = [('c', 'ACSetting'), ('a', 'Login'), ('url', 'drappall'), ('DDDDD', ACC), ('upass', PWD)]
url2 = 'http://%s:801/eportal/?%s' % (HOST, urllib.parse.urlencode(q2))
st, body, hdrs = fetch(url2)
print('GET', url2[:150])
print('   HTTP %s 长度 %d  Location=%s' % (st, len(body), hdrs.get('Location', '(无)')))
print('   正文前 300 字:', body[:300].replace('\n', ' '))
