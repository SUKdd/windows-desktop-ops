# -*- coding: utf-8 -*-
"""Read powercfg /energy LogEntry items (Severity/Name/Description/Details are
child elements, not attributes). Read-only."""
import os
import xml.etree.ElementTree as ET

P = os.path.join('\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_reports', 'energy.xml')
NS = '{http://schemas.microsoft.com/energy/2007}'


def strip(t):
    return t.split('}')[-1] if '}' in t else t


def txt(le, name):
    e = le.find(NS + name)
    return (e.text or '').strip() if e is not None else ''


root = ET.parse(P).getroot()

ri = root.find(NS + 'ReportInformation')
if ri is not None:
    print('=== ReportInformation ===')
    for k in ri:
        print('  %-14s %s' % (strip(k.tag), (k.text or '').strip()))

rows = []
for ts in root.findall(NS + 'Troubleshooter'):
    tname = (ts.findtext(NS + 'Name') or '').strip()
    for le in ts.iter(NS + 'LogEntry'):
        rows.append({
            'trouble': tname,
            'name': txt(le, 'Name'),
            'sev': txt(le, 'Severity'),
            'desc': txt(le, 'Description'),
            'details': txt(le, 'Details'),
        })

order = {'Error': 0, 'Warning': 1, 'Informational': 2}
rows.sort(key=lambda r: order.get(r['sev'], 9))

from collections import Counter
print('\n=== severity counts ===', dict(Counter(r['sev'] for r in rows)))

for i, r in enumerate(rows, 1):
    print('\n[%02d] %-14s | troubleshooter=%s | %s' % (i, r['sev'] or '?', r['trouble'], r['name']))
    if r['desc']:
        print('     %s' % r['desc'].replace('\n', '\n     '))
    if r['details']:
        d = r['details'].replace('\n', '\n     ')
        print('     DETAILS: %s' % d)
