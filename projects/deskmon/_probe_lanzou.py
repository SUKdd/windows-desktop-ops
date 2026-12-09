# -*- coding: utf-8 -*-
import re, urllib.request
url = 'https://wwbwf.lanzoul.com/MacBookDuoCode'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
html = urllib.request.urlopen(req, timeout=15).read().decode('utf-8', 'replace')
print('title:', re.search(r'<title>(.*?)</title>', html).group(1))
m = re.search(r'src="(/fn\?[^"]+)"', html)
print('iframe path:', (m.group(1)[:180] if m else None))
if m:
    fn = 'https://wwbwf.lanzoul.com' + m.group(1)
    req2 = urllib.request.Request(fn, headers={'User-Agent': 'Mozilla/5.0', 'Referer': url})
    try:
        body = urllib.request.urlopen(req2, timeout=15).read()
        print('fn bytes', len(body))
        text = body.decode('utf-8', 'replace')
        print(text[:2500])
        print('---patterns---')
        for pat in [r"ajaxm\.php", r"data\s*:\s*\{[^}]+\}", r"'sign'[^,\n]+", r"sign\s*[:=]\s*['\"][^'\"]+"]:
            print(pat, re.findall(pat, text)[:3])
    except Exception as e:
        print('fn err', type(e), e)
