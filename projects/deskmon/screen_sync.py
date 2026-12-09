# -*- coding: utf-8 -*-
"""Bidirectional screen-off sync prototype.

Two roles, one script:

  --watch  Detect local display on/off via the official Windows power
           notification (GUID_MONITOR_POWER_ON, received on a message-only
           window). On each change, notify the peer:
             --peer URL     POST {"state": "on"/"off"} to that URL
             --cmd "..."    run that command locally (used by the desktop to
                            reach the laptop over the existing SSH link)

  --off    Turn the local display off immediately (SC_MONITORPOWER).

  --state  Print the last known display state and exit (self-test helper).

Honesty rules: only real notifications are reported; if the notification
mechanism fails, the script exits nonzero instead of guessing.
"""
import argparse
import json
import socket
import sys
import threading
import time
import urllib.request

WM_POWERBROADCAST = 0x0218
PBT_POWERSETTINGCHANGE = 0x8013
HWND_MESSAGE = -3
WM_DISPLAYCHANGE = 0x007E

# GUID_MONITOR_POWER_ON: "The monitor power on state" (Windows SDK power.h)
GUID_MONITOR_POWER_ON = (0x0272B0E0, 0x8A11, 0x4D47, 0x917A, 0xD0A4A026D852)


def turn_display_off():
    """Ask Windows to power off the display. Returns True if the call went out."""
    if sys.platform != 'win32':
        return False
    import ctypes
    HWND_BROADCAST = 0xFFFF
    WM_SYSCOMMAND = 0x0112
    SC_MONITORPOWER = 0xF170
    res = ctypes.windll.user32.SendMessageTimeoutW(
        HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2,
        0x0002, 1000, ctypes.byref(ctypes.c_ulong()))
    return res != 0


class PowerWatcher:
    """Runs a message loop on a thread; state changes go to on_change."""

    def __init__(self, on_change):
        self.on_change = on_change
        self.state = None  # True = display on, False = display off
        self.error = None
        self.ready = threading.Event()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self.thread.start()
        self.ready.wait(10)
        if self.state is None:
            raise RuntimeError(self.error or 'Display notifications did not start')

    def _run(self):
        import ctypes
        from ctypes import wintypes
        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32

        GUID = ctypes.c_struct  # placeholder to keep linters quiet
        class GUID_(ctypes.Structure):
            _fields_ = [('a', ctypes.c_ulong), ('b', ctypes.c_ushort),
                        ('c', ctypes.c_ushort), ('d', ctypes.c_ubyte * 8)]

        class POWERBROADCAST_SETTING(ctypes.Structure):
            class _u(ctypes.Union):
                _fields_ = [('Data', ctypes.c_byte * 1), ('pad', ctypes.c_ubyte * 16)]
            _anonymous_ = ('u',)
            _fields_ = [('PowerSetting', GUID_), ('DataLength', wintypes.DWORD), ('u', _u)]

        g = GUID_()
        g.a, g.b, g.c = GUID_MONITOR_POWER_ON[:3]
        g.d = (ctypes.c_ubyte * 8)(*GUID_MONITOR_POWER_ON[3:])

        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_longlong, wintypes.HWND,
                                     ctypes.c_uint, ctypes.c_size_t, ctypes.c_longlong)

        def handle_exit():
            kernel32.PostThreadMessageW(thread_id, 0x0012, 0, 0)  # WM_QUIT

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == WM_POWERBROADCAST and wparam == PBT_POWERSETTINGCHANGE:
                setting = ctypes.cast(lparam, ctypes.POINTER(POWERBROADCAST_SETTING)).contents
                if bytes(setting.PowerSetting.d) == bytes(g.d) and setting.DataLength >= 1:
                    new_state = bool(setting.Data[0])
                    if new_state != self.state:
                        self.state = new_state
                        self.on_change(new_state)
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        try:
            proc = WNDPROC(wndproc)
            wc = wintypes.WNDCLASSW()
            wc.lpfnWndProc = proc
            wc.lpszClassName = 'DeskMonScreenSync%d' % (socket.getpid() ^ int(time.time()))
            if not user32.RegisterClassW(ctypes.byref(wc)):
                raise OSError('RegisterClassW failed')
            hwnd = user32.CreateWindowExW(0, wc.lpszClassName, None, 0,
                                          0, 0, 0, 0, HWND_MESSAGE, None, None, None)
            if not hwnd:
                raise OSError('CreateWindowExW failed')
            hwnd = ctypes.c_void_p(hwnd) if not isinstance(hwnd, int) else hwnd
            if not user32.RegisterPowerSettingNotification(hwnd, ctypes.byref(g), 0):
                raise OSError('RegisterPowerSettingNotification failed')
            # Initial state is unknown; report the first notification whatever it is.
            thread_id = kernel32.GetCurrentThreadId()
            self.ready.set()
            msg = wintypes.MSG()
            while not self.stop.is_set():
                r = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if r <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            user32.DestroyWindow(hwnd)
        except Exception as exc:  # pragma: no cover - diagnostics only
            self.error = str(exc)
            self.ready.set()

    def stop_watching(self):
        self.stop.set()


def notify(url, state):
    try:
        req = urllib.request.Request(url, method='POST',
                                     data=json.dumps({'state': 'on' if state else 'off'}).encode(),
                                     headers={'Content-Type': 'application/json'})
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=5).read()
        return True
    except Exception as exc:
        print('[sync] peer notification failed: %s' % exc, flush=True)
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--watch', action='store_true')
    ap.add_argument('--off', action='store_true')
    ap.add_argument('--state', action='store_true')
    ap.add_argument('--peer', help='POST display-state changes to this URL')
    ap.add_argument('--cmd', help='run this command when the display turns OFF')
    ap.add_argument('--once-off-only', action='store_true',
                    help='only fire the peer action on the on->off edge')
    a = ap.parse_args()

    if a.off:
        print('DISPLAY OFF REQUEST: %s' % turn_display_off())
        return 0
    if a.state:
        print('use --watch for live state; this builds no window')
        return 0
    if not a.watch:
        ap.error('choose --watch, --off or --state')

    log = lambda m: print('[sync %s] %s' % (time.strftime('%H:%M:%S'), m), flush=True)

    def on_change(state_on):
        log('display is now %s' % ('ON' if state_on else 'OFF'))
        if not state_on:
            if a.cmd:
                import subprocess
                log('running peer command')
                subprocess.Popen(a.cmd, shell=True)
            if a.peer:
                notify(a.peer, False)
        else:
            if a.peer:
                notify(a.peer, True)

    watcher = PowerWatcher(on_change)
    log('watching display power notifications...')
    watcher.start()
    log('notification channel established (state=%s)' % watcher.state)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    watcher.stop_watching()
    return 0


if __name__ == '__main__':
    sys.exit(main())
