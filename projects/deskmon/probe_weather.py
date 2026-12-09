"""Probe: which weather / air-quality endpoints can this desktop reach?

Read-only network test. Sends nothing to the laptop, changes no settings.
"""
import json
import socket
import urllib.request
import urllib.error

PROXY = 'http://127.0.0.1:7897'

TARGETS = [
    ('open-meteo forecast',
     'https://api.open-meteo.com/v1/forecast?latitude=39.9042&longitude=116.4074'
     '&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code'
     '&timezone=auto'),
    ('open-meteo air quality',
     'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=39.9042&longitude=116.4074'
     '&current=pm2_5,pm10,us_aqi,european_aqi&timezone=auto'),
    ('ip-api geolocation', 'http://ip-api.com/json/?fields=status,country,regionName,city,lat,lon,timezone'),
    ('ipapi.co geolocation', 'https://ipapi.co/json/'),
    ('ipinfo.io geolocation', 'https://ipinfo.io/json'),
]


def probe(name, url, use_proxy):
    handler = urllib.request.ProxyHandler(
        {'http': PROXY, 'https': PROXY} if use_proxy else {})
    opener = urllib.request.build_opener(handler)
    req = urllib.request.Request(url, headers={'User-Agent': 'DeskMon/1.0'})
    try:
        with opener.open(req, timeout=10) as r:
            body = r.read(400).decode('utf-8', 'replace')
            return 'OK %s | %s' % (r.status, ' '.join(body.split())[:170])
    except urllib.error.HTTPError as e:
        return 'HTTP %s | %s' % (e.code, ' '.join(e.read(160).decode('utf-8', 'replace').split())[:120])
    except Exception as e:
        return '%s: %s' % (type(e).__name__, e)


print('=== local DeskMon service ===')
s = socket.socket()
s.settimeout(3)
try:
    s.connect(('127.0.0.1', 8777))
    print('127.0.0.1:8777 LISTENING')
except Exception as e:
    print('127.0.0.1:8777', e)
finally:
    s.close()

print()
print('=== direct connection (no proxy) ===')
for name, url in TARGETS:
    print('%-24s %s' % (name, probe(name, url, False)))

print()
print('=== through local proxy %s ===' % PROXY)
for name, url in TARGETS:
    print('%-24s %s' % (name, probe(name, url, True)))

print()
print('=== system proxy env ===')
print(json.dumps({k: v for k, v in urllib.request.getproxies().items()}))
