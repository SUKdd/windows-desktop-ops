# -*- coding: utf-8 -*-
import json, urllib.request, urllib.parse, re, os

# Get fresh sign from iframe
page = 'https://wwbwf.lanzoul.com/MacBookDuoCode'
req = urllib.request.Request(page, headers={'User-Agent': 'Mozilla/5.0'})
html = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', 'replace')
m = re.search(r'src="(/fn\?[^"]+)"', html)
fn_url = 'https://wwbwf.lanzoul.com' + m.group(1)
req2 = urllib.request.Request(fn_url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': page})
body = urllib.request.urlopen(req2, timeout=15).read().decode('utf-8', 'replace')
sign = re.search(r"wp_sign\s*=\s*'([^']+)'", body).group(1)
print('sign', sign[:40])

data = urllib.parse.urlencode({
    'action': 'downprocess',
    'websignkey': 'tOUR',
    'signs': 'tOUR',
    'sign': sign,
    'websign': '',
    'kd': 0,
    'ves': 1,
}).encode()
req3 = urllib.request.Request(
    'https://wwbwf.lanzoul.com/ajaxfile.php?file=317363794',
    data=data,
    headers={
        'User-Agent': 'Mozilla/5.0',
        'Referer': fn_url,
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-Requested-With': 'XMLHttpRequest',
    },
)
try:
    resp = urllib.request.urlopen(req3, timeout=20).read().decode('utf-8', 'replace')
    print('ajax resp', resp[:500])
    j = json.loads(resp)
    print('json', j)
    if j.get('zt') == 1:
        dom = j.get('dom') or 'https://developer2.lanrar.com'
        down = dom.rstrip('/') + '/file/' + j['url']
        print('down', down)
        req4 = urllib.request.Request(down, headers={
            'User-Agent': 'Mozilla/5.0',
            'Referer': page,
            'Accept': '*/*',
        })
        r4 = urllib.request.urlopen(req4, timeout=90)
        data = r4.read()
        out = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\MacBook-Duo-Code.zip'
        open(out, 'wb').write(data)
        print('saved', out, 'bytes', len(data), 'ct', r4.headers.get('Content-Type'), 'cd', r4.headers.get('Content-Disposition'))
        print('head', data[:80])
except Exception as e:
    print('ERR', type(e), e)
