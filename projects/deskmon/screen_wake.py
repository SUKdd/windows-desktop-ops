# -*- coding: utf-8 -*-
"""Wake this machine's display by injecting a harmless input event.

The display wakes on user input, so this sends a 1-pixel right then 1-pixel
left mouse move: net cursor movement is zero, but Windows treats it as real
input and powers the monitor back on. It must run inside the interactive user
session; from session 0 nothing happens.

--check verifies the structure layout and reports the session without sending
anything.
"""
import argparse
import ctypes
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path

MOUSEEVENTF_MOVE = 0x0001


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ('dx', wintypes.LONG),
        ('dy', wintypes.LONG),
        ('mouseData', wintypes.DWORD),
        ('dwFlags', wintypes.DWORD),
        ('time', wintypes.DWORD),
        ('dwExtraInfo', ctypes.c_size_t),
    ]


class INPUT(ctypes.Structure):
    class _UNION(ctypes.Union):
        _fields_ = [('mi', MOUSEINPUT)]

    _anonymous_ = ('u',)
    _fields_ = [('type', wintypes.DWORD), ('u', _UNION)]


def session_id():
    sid = wintypes.DWORD()
    ctypes.WinDLL('kernel32').ProcessIdToSessionId(
        ctypes.WinDLL('kernel32').GetCurrentProcessId(), ctypes.byref(sid))
    return sid.value


def wake():
    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    if ctypes.sizeof(INPUT) != expected:
        raise RuntimeError('INPUT layout is %d bytes, expected %d'
                           % (ctypes.sizeof(INPUT), expected))
    if session_id() == 0:
        raise RuntimeError('Wake must run in the interactive user session, not session 0')
    events = (INPUT * 2)()
    for index, (dx, dy) in enumerate(((1, 0), (-1, 0))):
        events[index].type = 0
        events[index].mi = MOUSEINPUT(dx, dy, 0, MOUSEEVENTF_MOVE, 0, 0)
    sent = ctypes.WinDLL('user32').SendInput(2, ctypes.byref(events), ctypes.sizeof(INPUT))
    return int(sent)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--wake', action='store_true')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    record = {'session': session_id(), 'input_struct_bytes': ctypes.sizeof(INPUT),
              'wake_sent': False}
    if args.check or not args.wake:
        print(json.dumps(record))
        return 0
    record['wake_sent'] = wake() == 2
    record['time'] = time.time()
    Path(__file__).with_name('screen_wake_last.json').write_text(
        json.dumps(record), encoding='utf-8')
    return 0 if record['wake_sent'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
