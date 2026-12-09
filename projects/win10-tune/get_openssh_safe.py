# -*- coding: utf-8 -*-
"""
下载 Win32-OpenSSH 安装包（安全版）。

安全约定（防止再覆盖别人的文件）：
  * 先写到 OpenSSH-Win64.zip.part，校验通过后才原子改名成正式文件名
  * 正式文件已存在且是完整 zip 时，直接跳过，绝不覆盖
"""
import json
import os
import ssl
import sys
import time
import zipfile
import urllib.request

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

import functools
print = functools.partial(print, flush=True)

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'OpenSSH-Win64.zip')
PART = OUT + '.part'

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

# 镜像前缀（空字符串 = 直连）
MIRRORS = [
    'https://ghfast.top/',
    'https://ghproxy.net/',
    'https://gh-proxy.com/',
    'https://ghp.ci/',
    'https://hub.gitmirror.com/',
    'https://ghproxy.cc/',
    'https://gh.ddlc.top/',
    '',
]

API = 'https://api.github.com/repos/PowerShell/Win32-OpenSSH/releases/latest'
FALLBACK = ('https://github.com/PowerShell/Win32-OpenSSH/releases/download/'
            'v9.5.0.0p1-Beta/OpenSSH-Win64.zip')


def is_valid_zip(path):
    try:
        if os.path.getsize(path) < 1024 * 1024:
            return False
        if not zipfile.is_zipfile(path):
            return False
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
        return any(n.lower().endswith('sshd.exe') for n in names)
    except Exception:
        return False


# --- 0. 已存在完整文件就别动 ---
if os.path.exists(OUT) and is_valid_zip(OUT):
    print('已存在完整的 OpenSSH-Win64.zip（%.2f MB），跳过下载。'
          % (os.path.getsize(OUT) / 1048576))
    sys.exit(0)

# --- 1. 取下载地址 ---
urls = []
try:
    req = urllib.request.Request(API, headers={'User-Agent': 'workbuddy-ai'})
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        data = json.loads(r.read().decode('utf-8'))
    print('最新 Release:', data.get('tag_name'))
    for a in data.get('assets', []):
        if a['name'] == 'OpenSSH-Win64.zip':
            urls.append(a['browser_download_url'])
            print('  资源大小: %.2f MB' % (a.get('size', 0) / 1048576))
            break
except Exception as e:
    print('读取 Release 信息失败:', e)

urls.append(FALLBACK)

# --- 2. 逐个镜像 × 逐个地址尝试 ---
ok = False
for asset in urls:
    for m in MIRRORS:
        full = (m + asset) if m else asset
        label = (m if m else '(直连 GitHub)')
        print('\n尝试: %s' % label)
        try:
            t0 = time.time()
            req = urllib.request.Request(full, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=20, context=ctx) as r, open(PART, 'wb') as f:
                total = 0
                last = 0
                while True:
                    chunk = r.read(262144)
                    if not chunk:
                        break
                    f.write(chunk)
                    total += len(chunk)
                    if total - last >= 1048576:
                        last = total
                        print('   %.1f MB  (%.1f KB/s)' % (total / 1048576,
                              total / 1024 / max(time.time() - t0, 0.01)))
                    if time.time() - t0 > 900:
                        raise TimeoutError('超过 900 秒')
            print('   下载完成 %.2f MB，用时 %.0f 秒' % (total / 1048576, time.time() - t0))

            if is_valid_zip(PART):
                os.replace(PART, OUT)      # 原子改名，只在完整时才动正式文件
                print('   校验通过，已保存为 %s' % OUT)
                ok = True
                break
            else:
                print('   校验失败（不是完整 zip），丢弃')
                os.remove(PART)
        except Exception as e:
            print('   失败:', e)
            if os.path.exists(PART):
                try:
                    os.remove(PART)
                except OSError:
                    pass
    if ok:
        break

if not ok:
    print('\n所有镜像都失败。可跳过——老机器有网时用 Windows Update 装即可。')
    sys.exit(1)
