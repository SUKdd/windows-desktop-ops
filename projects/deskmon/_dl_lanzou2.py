# -*- coding: utf-8 -*-
import json, re, ssl, urllib.request, http.cookiejar

page = 'https://wwbwf.lanzoul.com/MacBookDuoCode'
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(cj),
    urllib.request.HTTPSHandler(context=ssl._create_unverified_context()),
)

def get(url, data=None, headers=None):
    h = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h)
    return opener.open(req, timeout=30)

html = get(page).read().decode('utf-8', 'replace')
m = re.search(r'src="(/fn\?[^"]+)"', html)
fn_url = 'https://wwbwf.lanzoul.com' + m.group(1)
body = get(fn_url, headers={'Referer': page}).read().decode('utf-8', 'replace')
sign = re.search(r"wp_sign\s*=\s*'([^']+)'", body).group(1)
print('sign ok')

data = (
    'action=downprocess&websignkey=tOUR&signs=tOUR&sign=' + sign +
    '&websign=&kd=0&ves=1'
).encode()
resp = get(
    'https://wwbwf.lanzoul.com/ajaxfile.php?file=317363794',
    data=data,
    headers={
        'Referer': fn_url,
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-Requested-With': 'XMLHttpRequest',
        'Origin': 'https://wwbwf.lanzoul.com',
    },
).read().decode('utf-8', 'replace')
print('ajax', resp[:200])
j = json.loads(resp)
url_path = j['url']
for dom in [j.get('dom'), 'https://developer2.lanrar.com', 'https://dlw.lanzoux.com']:
    if not dom:
        continue
    down = dom.rstrip('/') + '/file/' + url_path
    print('try', down[:80])
    try:
        r = get(down, headers={'Referer': fn_url})
        data = r.read()
        ct = r.headers.get('Content-Type', '')
        print('  ct', ct, 'len', len(data), 'head', data[:30])
        if data[:2] == b'PK' or 'zip' in ct or len(data) > 100000:
            out = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\MacBook-Duo-Code.zip'
            open(out, 'wb').write(data)
            print('SAVED', out, len(data))
            break
        else:
            print(data[:500].decode('utf-8', 'replace'))
    except Exception as e:
        print('  err', e)
