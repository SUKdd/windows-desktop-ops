# -*- coding: utf-8 -*-
"""本机对照组 #4：
  - Disk\\TimeOutValue / PollBootPartitionTimeout / SearchOrderConfig
  - 字体数量与体积（对比老机器 346 个 / 445.9 MB）
  - 会话初始化相关
只读。"""
import os
import winreg as wr

def val(root, path, name):
    try:
        with wr.OpenKey(root, path, 0, wr.KEY_READ) as k:
            v, t = wr.QueryValueEx(k, name)
            return v
    except Exception as e:
        return 'ERR:%s' % e

HKLM = wr.HKEY_LOCAL_MACHINE

print('=== 本机对照 ===')
checks = [
    ('Disk\\TimeOutValue', r'SYSTEM\CurrentControlSet\Services\Disk', 'TimeOutValue'),
    ('storahci\\TimeOutValue', r'SYSTEM\CurrentControlSet\Services\storahci', 'TimeOutValue'),
    ('PnP\\PollBootPartitionTimeout', r'SYSTEM\CurrentControlSet\Control\PnP', 'PollBootPartitionTimeout'),
    ('DriverSearching\\SearchOrderConfig',
     r'SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching', 'SearchOrderConfig'),
    ('Device Metadata\\PreventDeviceMetadataFromNetwork',
     r'SOFTWARE\Microsoft\Windows\CurrentVersion\Device Metadata', 'PreventDeviceMetadataFromNetwork'),
]
for label, path, name in checks:
    print('  %-46s = %s' % (label, val(HKLM, path, name)))

# --- 字体 ---
print()
print('=== 字体对照 ===')
for d in (os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'Fonts'),):
    tot = 0
    n = 0
    biggest = []
    try:
        for f in os.listdir(d):
            p = os.path.join(d, f)
            if os.path.isfile(p):
                s = os.path.getsize(p)
                tot += s
                n += 1
                biggest.append((s, f))
    except Exception as e:
        print('  读目录失败:', e)
        continue
    biggest.sort(reverse=True)
    print('  目录: %s' % d)
    print('  文件数 = %d   合计 = %.1f MB' % (n, tot / 1024.0 / 1024.0))
    print('  最大的 12 个:')
    for s, f in biggest[:12]:
        print('     %8.2f MB  %s' % (s / 1024.0 / 1024.0, f))

# 字体缓存文件
print()
print('=== 字体缓存 ===')
for p in (r'C:\Windows\System32\FNTCACHE.DAT',
          r'C:\Windows\Fonts\StaticCache.dat',
          r'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache\StaticCache.dat'):
    if os.path.exists(p):
        st = os.stat(p)
        import time
        print('  %-70s %10.2f MB  改于 %s' % (
            p, st.st_size / 1024.0 / 1024.0,
            time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime))))
    else:
        print('  %-70s (不存在)' % p)
