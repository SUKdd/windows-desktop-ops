# -*- coding: utf-8 -*-
"""Dump the raw XML structure of powercfg /energy output so we can find the
real element names. Read-only."""
import os
import xml.etree.ElementTree as ET

P = os.path.join('\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_reports', 'energy.xml')
print('file:', P, os.path.getsize(P), 'bytes')

tree = ET.parse(P)
root = tree.getroot()
print('root tag  :', root.tag)
print('root attrs:', root.attrib)


def strip(t):
    return t.split('}')[-1] if '}' in t else t


print('\n=== depth-1 children ===')
for c in root:
    kids = [strip(k.tag) for k in c]
    print('  <%-28s> attrs=%s  children=%s' % (strip(c.tag), c.attrib, kids[:12]))

print('\n=== depth-2 sample (first 40 unique tag paths) ===')
seen = {}
for c in root:
    for k in c:
        p = strip(c.tag) + '/' + strip(k.tag)
        seen.setdefault(p, 0)
        seen[p] += 1
for p, n in seen.items():
    print('  %-60s x%d' % (p, n))

print('\n=== depth-3 sample ===')
seen3 = {}
for c in root:
    for k in c:
        for g in k:
            p = strip(c.tag) + '/' + strip(k.tag) + '/' + strip(g.tag)
            seen3.setdefault(p, 0)
            seen3[p] += 1
for p, n in sorted(seen3.items()):
    print('  %-70s x%d' % (p, n))
