# -*- coding: utf-8 -*-
"""Read powercfg /energy LogEntry items. Read-only."""
import os
import xml.etree.ElementTree as ET

P = os.path.join('\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_reports', 'energy.xml')
NS = '{http://schemas.microsoft.com/energy/2007}'


def strip(t):
    return t.split('}')[-1] if '}' in t else t


root = ET.parse(P).getroot()

print('=== LogEntry raw sample (first 3) ===')
n = 0
for ts in root.findall(NS + 'Troubleshooter'):
    for le in ts.iter(NS + 'LogEntry'):
        n += 1
        if n <= 3:
            print('attrs :', le.attrib)
            print('kids  :', [(strip(k.tag), (k.text or '')[:120]) for k in le])
            print('-' * 60)

print('\n=== all %d LogEntry ===' % n)
rows = []
for ts in root.findall(NS + 'Troubleshooter'):
    tname = (ts.findtext(NS + 'Name') or '').strip()
    for le in ts.iter(NS + 'LogEntry'):
        a = le.attrib
        sev = a.get('Severity') or a.get('severity') or ''
        msg = ''
        for k in le:
            if strip(k.tag).lower() in ('message', 'text', 'description'):
                msg = (k.text or '').strip()
        rows.append((sev, tname, msg, a))

order = {'Error': 0, 'Warning': 1, 'Informational': 2}
rows.sort(key=lambda r: order.get(r[0], 9))
for i, (sev, tname, msg, a) in enumerate(rows, 1):
    print('\n[%02d] %-14s | %s' % (i, sev or '(no sev)', tname))
    if msg:
        print('     %s' % msg.replace('\n', '\n     '))
    extra = {k: v for k, v in a.items() if k.lower() not in ('severity',)}
    if extra:
        print('     attrs: %s' % extra)
