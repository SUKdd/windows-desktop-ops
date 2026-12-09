# -*- coding: utf-8 -*-
"""Dump raw XML of the Error-severity LogEntry (details live in child elements)."""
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
i = 0
for ts in root.findall(NS + 'Troubleshooter'):
    for le in ts.iter(NS + 'LogEntry'):
        if txt(le, 'Severity') != 'Error':
            continue
        i += 1
        print('\n' + '=' * 78)
        print('[Error %d] troubleshooter=%s  name=%s' % (
            i, (ts.findtext(NS + 'Name') or '').strip(), txt(le, 'Name')))
        print('-' * 78)
        print(ET.tostring(le, encoding='unicode'))
