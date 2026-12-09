# -*- coding: utf-8 -*-
"""Find an SSH option spelling that actually works from this process."""
import os
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import display_wake as dw

HERE = pathlib.Path(dw.__file__).resolve().parent
KEY = HERE / '_keys/id_wb'
KNOWN = HERE / '_keys/known_hosts'
HOST = dw.HOST
CMD = 'schtasks /query /tn DeskMonScreenWake'

VARIANTS = [
    ('quoted known_hosts (current)',
     ['-o', 'UserKnownHostsFile="%s"' % KNOWN.as_posix()]),
    ('unquoted known_hosts',
     ['-o', 'UserKnownHostsFile=%s' % KNOWN.as_posix()]),
    ('accept-new + unquoted',
     ['-o', 'StrictHostKeyChecking=accept-new',
      '-o', 'UserKnownHostsFile=%s' % KNOWN.as_posix()]),
    ('NUL known_hosts (as show_on_laptop uses)',
     ['-o', 'UserKnownHostsFile=NUL']),
]

for label, extra in VARIANTS:
    args = [dw.ssh_command(), '-i', str(KEY), '-o', 'BatchMode=yes',
            '-o', 'ConnectTimeout=5'] + extra + [HOST, CMD]
    try:
        r = subprocess.run(args, capture_output=True, timeout=20,
                           stdin=subprocess.DEVNULL)
        out = (r.stdout.decode('gbk', 'replace') + r.stderr.decode('gbk', 'replace')).strip()
        print('%-42s rc=%d  %s' % (label, r.returncode, out.splitlines()[0][:90] if out else ''))
    except Exception as exc:
        print('%-42s EXCEPTION %s' % (label, exc))
