"""One-way desktop BAT helper. --check never requests display off."""
import argparse
import datetime
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
HOST = 'SKDD@192.168.5.184'
TASK = 'DeskMonScreenOffFollow'
SSH = 'C:/Program Files/Git/usr/bin/ssh.exe'
def _known_hosts_option():
    """Quote the path only when it contains a space.

    OpenSSH refuses a quoted value that has no space in it, with
    "command-line line 0: invalid quotes", which fails the whole call.
    """
    known = (HERE / '_keys/known_hosts').as_posix()
    return 'UserKnownHostsFile=' + ('"%s"' % known if ' ' in known else known)


OPTS = ['-i', str(HERE / '_keys/id_wb'), '-o', 'BatchMode=yes',
        '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=yes',
        '-o', _known_hosts_option()]


def run(command):
    return subprocess.run([SSH] + OPTS + [HOST, command], capture_output=True,
                          timeout=10, stdin=subprocess.DEVNULL)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--off', action='store_true')
    args = ap.parse_args()
    marker = HERE.parent / 'outputs/screen_follow_connection_test.txt'
    if args.check:
        result = run('whoami')
        output = result.stdout.decode('utf-8', 'replace').strip()
        if result.returncode or 'skdd' not in output.lower():
            print('Connection check FAILED:', result.stderr.decode('utf-8', 'replace'))
            return 1
        text = 'PASS - LAPTOP SSH CONNECTED\nTime: ' + datetime.datetime.now().isoformat() + '\nRemote user: ' + output + '\nNo screen-off command executed.\n'
        marker.write_text(text, encoding='utf-8')
        print(text)
        return 0
    if args.off:
        # Record the baseline so the resident watcher can detect the desktop
        # display coming back on and wake the laptop to match. A failure here
        # must be visible: a silent one means the laptop never wakes.
        try:
            import display_wake
            display_wake.mark_display_off()
        except Exception as exc:
            print('WARNING: could not record the display-off marker: %s' % exc)
        try:
            result = run('schtasks /run /tn ' + TASK)
            success = result.returncode == 0
            text = result.stdout.decode('gbk', 'replace') + result.stderr.decode('gbk', 'replace')
        except (OSError, subprocess.TimeoutExpired) as exc:
            success, text = False, str(exc)
        (HERE / 'screen_follow_last.log').write_text(datetime.datetime.now().isoformat() + '\n' + text, encoding='utf-8')
        return 0 if success else 1
    ap.print_help()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
