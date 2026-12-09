# -*- coding: utf-8 -*-
"""Offline regression test. Does not change or deploy deskmon_tui.py.

Uses fixed SAMPLE data, not live sensor readings. Width is calculated here
independently of the renderer. Console/font behavior requires a separate test.
"""
import html
import importlib.util
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parent
ANSI = re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')


def item(sid, num, unit, group, kind):
    return dict(id=sid, label=sid, num=num, value=str(num), unit=unit,
                group=group, kind=kind)


SAMPLE = dict(host='SAMPLE-DESKTOP', age=0.5, err=None, src='FIXED TEST DATA', items=[
    item('TCPUPKG', 53, 'C', '温度', 'temp'),
    item('TGPU1', 56, 'C', '温度', 'temp'),
    item('PCPUPKG', 48.68, 'W', '功耗', 'power'),
    item('PGPU1', 27.43, 'W', '功耗', 'power'),
    # Overlapping subcomponent and percentage fields must NOT enter the sum.
    item('PCPUIAC', 46.85, 'W', '功耗', 'power'),
    item('PGPU1TDPP', 15, '%', '功耗', 'pct'),
    item('SCPUUTI', 14, '%', '负载', 'pct'),
    item('SGPU1UTI', 8, '%', '负载', 'pct'),
    item('SCPUCLK', 5287, 'MHz', '频率', 'freq'),
    item('SGPU1CLK', 1065, 'MHz', '频率', 'freq'),
    item('SNIC6DLRATE', 1024, 'KB/s', '网络', 'net'),
    item('SNIC6ULRATE', 128, 'KB/s', '网络', 'net'),
] + [item('TCC-1-%d' % i, 40+i, 'C', '温度', 'temp') for i in range(1, 15)])
EMPTY = dict(host='SAMPLE-DESKTOP', age=99, items=[], err='OFFLINE TEST')
STALE = dict(SAMPLE, age=30)


def width(line):
    text = ANSI.sub('', line)
    return sum(0 if unicodedata.combining(c) else
               2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1
               for c in text)


def main():
    spec = importlib.util.spec_from_file_location('tested_tui', ROOT / 'deskmon_tui.py')
    tui = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tui)
    results = ['DeskMon isolated rendering test',
               'Source: fixed SAMPLE data; NO network, deployment or desktop changes.', '']
    samples = None
    for cols, rows in [(168,45), (150,48), (120,40), (80,25), (50,20), (30,10)]:
        for tag, data in [('sample', SAMPLE), ('offline', EMPTY), ('stale', STALE)]:
            tui.HIST['dl'].clear()
            tui.HIST['ul'].clear()
            lines = tui.render(data, cols, rows)
            widths = [width(line) for line in lines]
            maximum = max(widths, default=0)
            assert maximum <= cols, (tag, cols, rows, widths)
            assert len(lines) <= rows, (tag, cols, rows, len(lines))
            # Current layout deliberately reserves the final column and row.
            assert maximum < cols and len(lines) < rows
            plain = '\n'.join(ANSI.sub('', line) for line in lines)
            assert plain.isascii(), 'Ambiguous-width glyph in ASCII layout'
            assert '\r' not in plain and '\t' not in plain
            if cols == 168 and tag == 'sample':
                assert '76.1 watts' in plain, 'Expected component sum, excluding subcomponents'
                assert 'Whole-computer power: Not measured' in plain
                assert 'TCC-1-' not in plain
                assert 'Processor 1 / Core 14' in plain
                for section in ('PROCESSOR / Central Processing Unit', 'GRAPHICS CARD / Graphics Processing Unit', 'NETWORK TRANSFER', 'COMPONENT TEMPERATURES', 'READING GUIDE', 'Power consumption', 'Clock frequency', 'Download speed', 'Upload speed'):
                    assert section in plain, section
                samples = plain
                print('168x45 independent per-line widths:', file=sys.stderr)
                for number, (line, cells) in enumerate(zip(lines, widths), 1):
                    print('%02d width=%3d %s' % (number, cells, ANSI.sub('', line)), file=sys.stderr)
            if tag in ('offline', 'stale'):
                assert 'SIGNAL LOST' in plain
                if cols >= 50:
                    assert 'Offline' in plain
                assert '76.1 watts' not in plain, 'Stale power must not appear live'
            results.append('PASS %-7s %3dx%-2d max_width=%3d lines=%2d' %
                           (tag, cols, rows, maximum, len(lines)))
    results += ['', '18/18 cases passed.',
                'Verified: computed width/height, ASCII output, stale state, non-overlapping power sum.',
                'NOT verified: actual laptop font metrics, desktop display, or deployment.',
                '', '168x45 SAMPLE FRAME (fixed values, not live readings):', samples]
    text = '\n'.join(results) + '\n'
    print(text)
    output = ROOT.parent / 'outputs' / 'deskmon_render_test.txt'
    output.write_text(text, encoding='utf-8')
    print('Report:', output)


if __name__ == '__main__':
    main()
