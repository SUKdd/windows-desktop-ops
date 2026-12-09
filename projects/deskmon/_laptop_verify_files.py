# -*- coding: utf-8 -*-
"""笔记本本地核对：文件是否已是新版 + 资源图是否在 + GUI能否加载。"""
import os
import sys
import time
from pathlib import Path

d = Path(r'C:\Users\SKDD\DeskMon')
sys.path.insert(0, str(d))

gui = d / 'deskmon_gui.py'
tui = d / 'deskmon_tui.py'
adv = d / 'weather_advice.py'
assets = d / 'assets'

for p in (gui, tui, adv):
    if p.exists():
        print('FILE', p.name, 'size', p.stat().st_size,
              'mtime', time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(p.stat().st_mtime)))
    else:
        print('FILE', p.name, 'MISSING')

print('ASSETS_DIR', assets.is_dir())
if assets.is_dir():
    for n in sorted(os.listdir(assets)):
        p = assets / n
        print('ASSET', n, p.stat().st_size,
              time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(p.stat().st_mtime)))

# 新版特征：deskmon_gui 里应有 outfit_asset_path / ASSET_DIR / What to wear today
text = gui.read_text(encoding='utf-8', errors='replace')
for key in ('outfit_asset_path', 'ASSET_DIR', 'What to wear today', 'outfit_tshirt.png', 'draw_outfit_page'):
    print('HAS', key, key in text)

import deskmon_gui as g
print('IMPORT_OK')
print('ASSET_DIR', g.ASSET_DIR)
print('PATH_tshirt', g.outfit_asset_path('tshirt'))
print('PATH_exists', bool(g.outfit_asset_path('tshirt') and g.outfit_asset_path('tshirt').exists()))
print('PIL', g.Image is not None)
print('VERSION_MARK', 'PNG outfits' if 'outfit_tshirt.png' in text else 'OLD_CANVAS_ONLY')
print('VERIFY_DONE')
