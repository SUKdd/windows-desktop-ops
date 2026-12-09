# -*- coding: utf-8 -*-
"""1) 解析 powercfg /energy 报告，点名有问题的设备/驱动
   2) 从审计日志里捞回被截断的 A/B 时间线，找 80 秒空档
"""
import os
import re
import xml.etree.ElementTree as ET

REPORTS = '\\\\DESKTOP-HRJVEKE\\更新改造\\win10-tune\\_reports'
ENERGY = os.path.join(REPORTS, 'energy.xml')
AUDIT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     '_logs', 'agent_commands.log')


def tag(t):
    return t.split('}')[-1]


print('=' * 78)
print('  [1] powercfg /energy —— 错误 / 警告 / 信息')
print('=' * 78)
if not os.path.exists(ENERGY):
    print('  文件不存在:', ENERGY)
else:
    root = ET.parse(ENERGY).getroot()
    for sect in root:
        s = tag(sect.tag)
        if s not in ('Errors', 'Warnings', 'Informational'):
            continue
        print()
        print('  ' + '=' * 70)
        print('  【%s】共 %d 项' % (s, len(list(sect))))
        print('  ' + '=' * 70)
        for issue in sect:
            fields = {}
            for c in issue:
                fields[tag(c.tag)] = (c.text or '').strip()
            name = fields.get('Name', '')
            desc = fields.get('Description', '')
            print()
            print('  ◆ %s' % name)
            if desc:
                print('    说明: %s' % desc)
            for k, v in fields.items():
                if k in ('Name', 'Description'):
                    continue
                if len(v) > 300:
                    v = v[:300] + '...'
                print('    %-18s %s' % (k + ':', v))

print()
print('=' * 78)
print('  [2] 审计日志里 A/B 时间线（找 80 秒空档）')
print('=' * 78)
if not os.path.exists(AUDIT):
    print('  审计日志不存在:', AUDIT)
else:
    with open(AUDIT, 'r', encoding='utf-8', errors='replace') as f:
        raw = f.read()
    print('  审计日志 %.0f KB' % (len(raw) / 1024.0))
    # 定位最后一段（第八轮）
    idx = raw.rfind('_driverhunt.ps1')
    seg = raw[idx:] if idx > 0 else raw
    lines = seg.splitlines()
    print('  第八轮段落 %d 行' % len(lines))
    # 找 A/B 两节里的时间线行（以 ★ 或 HH:MM:SS 开头）
    print()
    keep = False
    for l in lines:
        if re.match(r'^\s*(A|B)\.\s', l):
            keep = True
            print()
            print('  ' + l.strip())
            continue
        if re.match(r'^\s*(C|D|E|F|G)\.\s', l):
            keep = False
        if not keep:
            continue
        s = l.strip()
        if re.match(r'^★?\d{2}:\d{2}:\d{2}', s):
            print('    ' + s[:150])
        elif s.startswith('窗口内事件') or s.startswith('时刻') or s.startswith('窗口 '):
            print('    ' + s[:150])
