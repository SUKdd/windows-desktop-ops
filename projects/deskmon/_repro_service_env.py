# -*- coding: utf-8 -*-
"""Reproduce the wake failure in an environment like the running service.

The service is started through WMI by deploy.py, so it has no console and a
different environment from an interactive shell. This launches the same probe
the same way and writes the result to a file, so the difference is visible.
"""
import base64
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
RUNTIME = pathlib.Path.home() / 'AppData/Local/DeskMon'
PROBE = HERE / '_svc_probe.py'
RESULT = HERE / '_svc_probe_result.txt'

PROBE_CODE = r'''
import os, pathlib, subprocess, sys, traceback
out = []
try:
    rt = pathlib.Path(os.environ["LOCALAPPDATA"]) / "DeskMon"
    sys.path.insert(0, str(rt))
    import display_wake as dw
    out.append("HOME = " + repr(os.environ.get("HOME")))
    out.append("USERPROFILE = " + repr(os.environ.get("USERPROFILE")))
    out.append("ssh = " + dw.ssh_command())
    key = str(dw.HERE / "_keys/id_wb")
    known = (dw.HERE / "_keys/known_hosts").as_posix()
    host = dw.HOST
    cmd = "schtasks /query /tn DeskMonScreenWake"

    variants = [
        ("A quoted known_hosts (current)",
         ["-o", 'UserKnownHostsFile="%s"' % known], None),
        ("B unquoted known_hosts",
         ["-o", "UserKnownHostsFile=%s" % known], None),
        ("C NUL known_hosts",
         ["-o", "UserKnownHostsFile=NUL"], None),
        ("D no UserKnownHostsFile, accept-new",
         ["-o", "StrictHostKeyChecking=accept-new"], None),
        ("E unquoted + HOME set",
         ["-o", "UserKnownHostsFile=%s" % known],
         dict(os.environ, HOME=os.environ.get("USERPROFILE", ""))),
        ("F quoted + HOME set",
         ["-o", 'UserKnownHostsFile="%s"' % known],
         dict(os.environ, HOME=os.environ.get("USERPROFILE", ""))),
    ]
    for label, extra, env in variants:
        args = [dw.ssh_command(), "-i", key, "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=5"] + extra + [host, cmd]
        try:
            r = subprocess.run(args, capture_output=True, timeout=25,
                               stdin=subprocess.DEVNULL, env=env)
            text = (r.stdout.decode("gbk", "replace")
                    + r.stderr.decode("gbk", "replace")).strip()
            first = text.splitlines()[0][:80] if text else ""
            out.append("%-38s rc=%d  %s" % (label, r.returncode, first))
        except Exception as exc:
            out.append("%-38s EXCEPTION %s" % (label, exc))
except Exception:
    out.append("PROBE FAILED:\n" + traceback.format_exc())
pathlib.Path(r"__RESULT__").write_text("\n".join(out), encoding="utf-8")
'''

PROBE_CODE = PROBE_CODE.replace('__RESULT__', str(RESULT))
PROBE.write_text(PROBE_CODE, encoding='utf-8')


def ps(cmd, timeout=120):
    b64 = base64.b64encode(cmd.encode('utf-16-le')).decode('ascii')
    r = subprocess.run(['powershell', '-NoProfile', '-EncodedCommand', b64],
                       capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace') + r.stderr.decode('gbk', 'replace')).strip()


if RESULT.exists():
    RESULT.unlink()

py = r'C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\python.exe'
cmdline = '"%s" "%s"' % (py, PROBE)
print('launching via WMI:', ps(
    "Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
    "-Arguments @{CommandLine='%s'} | Select-Object ProcessId,ReturnValue | ConvertTo-Json -Compress"
    % cmdline.replace("'", "''")))

for _ in range(30):
    time.sleep(1)
    if RESULT.exists():
        break
print('--- result ---')
print(RESULT.read_text(encoding='utf-8') if RESULT.exists() else '(no result file)')
