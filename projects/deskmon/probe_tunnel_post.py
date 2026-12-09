# -*- coding: utf-8 -*-
"""One-shot probe: can the laptop reach the desktop server via the tunnel?"""
import sys

sys.path.insert(0, r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon')
import show_on_laptop as s

REMOTE_CODE = '''import json, urllib.request
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
w = json.loads(op.open('http://127.0.0.1:8777/weather', timeout=15).read().decode('utf-8'))
print('ok', w.get('ok'), 'err', w.get('err'))
print('city', w['location']['city'], w['location']['region'])
print('current', w['current']['temperature_c'], w['current']['weather_text'], w['current']['humidity_pct'])
print('air', w['air']['pm2_5'], w['air']['pm10'], w['air']['us_aqi'], w['air']['level'])
print('hourly', len(w['hourly']))
d = json.loads(op.open('http://127.0.0.1:8777/data', timeout=15).read().decode('utf-8'))
print('sensors', len(d['items']), 'age', d['age'])
'''

local = r'C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon\_remote_probe.py'
with open(local, 'w', encoding='utf-8') as f:
    f.write(REMOTE_CODE)

pushed = s.push(local, 'C:/Users/SKDD/_remote_probe.py')
assert pushed[2] == 0, pushed
o, e, rc = s.ssh('& "C:/Program Files/Python312/python.exe" C:/Users/SKDD/_remote_probe.py')
print('OUT:', o)
print('ERR:', e)
print('RC:', rc)
