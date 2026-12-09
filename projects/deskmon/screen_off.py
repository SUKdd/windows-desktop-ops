"""Explicit display-off request. Importing or --check never turns off a display."""
import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--off', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    session = wintypes.DWORD()
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.ProcessIdToSessionId(kernel.GetCurrentProcessId(), ctypes.byref(session))
    user = ctypes.WinDLL('user32', use_last_error=True)
    send = user.SendMessageTimeoutW
    send.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t,
                     wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    send.restype = ctypes.c_ssize_t
    if args.check or not args.off:
        print(json.dumps({'api': 'ready', 'session': session.value, 'screen_off_executed': False}))
        return 0
    if session.value == 0:
        raise RuntimeError('Display off must run in the interactive user session, not SSH session 0')
    result = ctypes.c_size_t()
    started = time.time()
    ok = bool(send(0xffff, 0x112, 0xf170, 2, 0x0002, 1500, ctypes.byref(result)))
    record = {'time': started, 'session': session.value, 'request_sent': ok,
              'physical_screen_state': 'not verified'}
    Path(__file__).with_name('screen_off_last.json').write_text(json.dumps(record), encoding='utf-8')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
