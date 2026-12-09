# -*- coding: utf-8 -*-
"""截取笔记本 DeskMon 窗口本体（句柄 + GetWindowRect）。"""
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
    log('session=%s' % ctypes.windll.kernel32.WTSGetActiveConsoleSessionId())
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
        log('NO_WINDOW')
        return
    # prefer python.exe with --tab outfit in commandline
    pid, hwnd, title = handles[0]
    for p, h, t in handles:
        if 'outfit' in ps("Get-CimInstance Win32_Process -Filter \"ProcessId=%d\" | Select-Object -Expand CommandLine" % p).lower():
            pid, hwnd, title = p, h, t
            break
    log('target pid=%s hwnd=%s title=%r' % (pid, hwnd, title))

    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(1.5)

    rect = ctypes.wintypes.RECT()
    ok = user32.GetWindowRect(hwnd, ctypes.byref(rect))
    log('GetWindowRect ok=%s left=%s top=%s right=%s bottom=%s' % (
        ok, rect.left, rect.top, rect.right, rect.bottom))
    w, h = int(rect.right - rect.left), int(rect.bottom - rect.top)
    log('wh=%sx%s' % (w, h))

    if ok and w >= 400 and h >= 300:
        bbox = (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))
        log('grab bbox=%s' % (bbox,))
        img = ImageGrab.grab(bbox=bbox, all_screens=True)
    else:
        log('fallback fullscreen')
        img = ImageGrab.grab(all_screens=True)

    if SHOT.exists():
        try:
            SHOT.unlink()
        except Exception:
            pass
    img.save(SHOT)
    rgb = img.convert('RGB')
    # scan for DeskMon light bg #eff4f7 and mint shirt
    deskmon_bg = 0
    mint = 0
    for y in range(0, img.height, 8):
        for x in range(0, img.width, 8):
            r, g, b = rgb.getpixel((x, y))
            if abs(r - 239) < 8 and abs(g - 244) < 8 and abs(b - 247) < 8:
                deskmon_bg += 1
            if g > 170 and r < 170 and b > 130 and g > r + 30:
                mint += 1
    log('saved %s bytes=%s deskmon_bg_hits=%s mint=%s tl=%s mid=%s' % (
        img.size, SHOT.stat().st_size, deskmon_bg, mint,
        rgb.getpixel((3, 3)), rgb.getpixel((img.width // 2, img.height // 2))))
    log('WINDOW_SHOT_DONE')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        log('EXC\n' + traceback.format_exc())
