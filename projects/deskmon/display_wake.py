# -*- coding: utf-8 -*-
"""Watch for the desktop display coming back on, then wake the laptop display.

Windows exposes no simple polled "is the monitor on?" API, and registering for
the monitor power GUID requires a message window that is easy to get wrong.
Instead this uses the documented GetLastInputInfo: the display wakes on user
input, so the last-input tick is exactly the signal we need.

Screen_OFF.bat records the last-input tick when it switches the screens off.
Any later change to that tick means the user touched the desktop again - which
is what turns the desktop display back on - so the laptop is woken to match.
Only fires when the marker exists, i.e. only after a real screen-off request.
"""
import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCALAPPDATA = os.environ.get('LOCALAPPDATA') or str(Path.home() / 'AppData/Local')
RUNTIME = Path(LOCALAPPDATA) / 'DeskMon'
MARKER = RUNTIME / 'display_off_marker.json'
LOG = RUNTIME / 'display_wake.log'

HOST = 'SKDD@192.168.5.184'
TASK = 'DeskMonScreenWake'


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.UINT), ('dwTime', wintypes.DWORD)]


def last_input_tick():
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return None
    return int(info.dwTime)


def ssh_command():
    """The bundled OpenSSH client refuses this key; the Git one works."""
    for candidate in (r'C:\Program Files\Git\usr\bin\ssh.exe', 'ssh'):
        if candidate == 'ssh' or Path(candidate).exists():
            return candidate
    return 'ssh'


def _opts():
    """Options for the bundled SSH client.

    The known_hosts value must only be quoted when the path actually contains a
    space. OpenSSH rejects an embedded quote with "command-line line 0: invalid
    quotes", which silently broke every wake request from the service because
    its runtime path has no spaces.
    """
    known = (HERE / '_keys/known_hosts').as_posix()
    value = '"%s"' % known if ' ' in known else known
    return ['-i', str(HERE / '_keys/id_wb'), '-o', 'BatchMode=yes',
            '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'UserKnownHostsFile=%s' % value]


def _log(message):
    try:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        with LOG.open('a', encoding='utf-8') as handle:
            handle.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), message))
    except OSError:
        pass


def mark_display_off():
    """Record the current last-input tick as the baseline for wake detection."""
    tick = last_input_tick()
    try:
        RUNTIME.mkdir(parents=True, exist_ok=True)
        MARKER.write_text(json.dumps({'off_at': time.time(), 'tick': tick}), encoding='utf-8')
    except OSError as exc:
        _log('could not write marker: %s' % exc)
    return tick


def clear_marker():
    try:
        MARKER.unlink()
    except OSError:
        pass


def wake_laptop():
    try:
        result = subprocess.run([ssh_command()] + _opts() + [HOST, 'schtasks /run /tn ' + TASK],
                                capture_output=True, timeout=15, stdin=subprocess.DEVNULL)
        ok = result.returncode == 0
        detail = result.stderr.decode('utf-8', 'replace').strip()
    except Exception as exc:
        ok, detail = False, str(exc)
    _log('wake requested ok=%s %s' % (ok, detail))
    return ok


def watch(interval=2.0, on_wake=None, iterations=0):
    """Poll until stopped. Returns the number of wakes it triggered."""
    on_wake = on_wake or wake_laptop
    fired = 0
    loops = 0
    while True:
        loops += 1
        try:
            if MARKER.exists():
                data = json.loads(MARKER.read_text(encoding='utf-8'))
                tick = last_input_tick()
                if tick is not None and data.get('tick') is not None and tick != data['tick']:
                    clear_marker()
                    on_wake()
                    fired += 1
        except Exception as exc:
            _log('watch error: %s' % exc)
        if iterations and loops >= iterations:
            return fired
        time.sleep(interval)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mark-off', action='store_true')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--watch', action='store_true')
    args = parser.parse_args()

    if args.mark_off:
        print(json.dumps({'marker': str(MARKER), 'tick': mark_display_off()}))
        return 0
    if args.watch:
        print('watching for the display to come back on...', flush=True)
        watch()
        return 0
    print(json.dumps({
        'marker': str(MARKER), 'marker_exists': MARKER.exists(),
        'last_input_tick': last_input_tick(), 'log': str(LOG),
        'ssh': ssh_command(), 'laptop_task': TASK,
    }))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
