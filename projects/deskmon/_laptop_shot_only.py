# -*- coding: utf-8 -*-
"""只截已打开的 DeskMon 窗口；写详细日志。"""
import ctypes
import ctypes.wintypes
import subprocess
import time
import traceback
from pathlib import Path

from PIL import ImageGrab

LOG = Path(r'C:\Users\SKDD\_deskmon_shot_log.txt')
SHOT = Path(r'C:\Users\SKDD\_deskmon_outfit_shot.png')
user32 = ctypes.windll.user32


def log(msg):
    print(msg, flush=True)
    with LOG.open('a', encoding='utf-8') as f:
        f.write(str(msg) + '\n')


def ps(command):
    r = subprocess.run(['powershell', '-NoProfile', '-Command', command],
                       capture_output=True, text=True, errors='replace')
    return (r.stdout or '') + (r.stderr or '')


def main():
    log('SHOT_ONLY session=%s' % ctypes.windll.kernel32.WTSGetActiveConsoleSessionId())
    out = ps(
        "Get-Process python,pythonw -ErrorAction SilentlyContinue | "
        "Where-Object { $_.MainWindowTitle -like '*DeskMon*' } | "
        "ForEach-Object { Write-Output ($_.Id.ToString() + '|' + $_.MainWindowHandle.ToString() + '|' + $_.MainWindowTitle) }"
    )
    log('WINS:\n' + out)
    handles = []
    for line in out.splitlines():
        parts = line.strip().split('|')
        if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) > 0:
            handles.append((int(parts[0]), int(parts[1]), '|'.join(parts[2:])))
    if not handles:
        log('NO_DESKMON_WINDOW')
        return
    pid, hwnd, title = handles[0]
    log('target %s %s %r' % (pid, hwnd, title))
    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(1.2)
    rect = ctypes.wintypes.RECT()
    ok = user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = int(rect.right - rect.left), int(rect.bottom - rect.top)
    log('rect ok=%s %s,%s %sx%s' % (ok, rect.left, rect.top, w, h))
    if ok and w >= 400 and h >= 300:
        img = ImageGrab.grab(bbox=(int(rect.left), int(rect.top),
                                   int(rect.right), int(rect.bottom)),
                             all_screens=True)
    else:
        img = ImageGrab.grab(all_screens=True)
    if SHOT.exists():
        SHOT.unlink()
    img.save(SHOT)
    log('saved %s bytes=%s' % (img.size, SHOT.stat().st_size))
    log('SHOT_ONLY_DONE')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        log('EXC\n' + traceback.format_exc())
