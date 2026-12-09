# -*- coding: utf-8 -*-
"""List cmd.exe processes on the laptop and clear leftovers from our own scripts.

Only processes whose command line names one of our launcher files are stopped,
so the SSH host shell and anything else the user is running are left alone.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_on_laptop as s

REMOTE = r'''import json, subprocess
ps = r"C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"
list_cmd = ("Get-CimInstance Win32_Process -Filter \"Name='cmd.exe'\" | "
            "Select-Object ProcessId,CommandLine | ConvertTo-Json -Compress")
out = subprocess.run([ps, "-NoProfile", "-Command", list_cmd], capture_output=True)
raw = out.stdout.decode("gbk", "replace").strip()
print("CMD_PROCS", raw)
try:
    procs = json.loads(raw)
except Exception:
    procs = []
if isinstance(procs, dict):
    procs = [procs]
targets = [p for p in procs
           if any(tag in (p.get("CommandLine") or "")
                  for tag in ("_deskmon_shot.bat", "_deskmon_show.bat"))]
for proc in targets:
    pid = proc["ProcessId"]
    kill = ("Stop-Process -Id %d -Force -ErrorAction SilentlyContinue" % pid)
    subprocess.run([ps, "-NoProfile", "-Command", kill], capture_output=True)
    print("KILLED", pid, proc.get("CommandLine"))
print("KILLED_COUNT", len(targets))
'''

local = str(pathlib.Path(__file__).resolve().parent / '_remote_killcmd.py')
with open(local, 'w', encoding='utf-8') as handle:
    handle.write(REMOTE)

assert s.push(local, 'C:/Users/SKDD/_remote_killcmd.py')[2] == 0
out, err, rc = s.ssh('& "C:/Program Files/Python312/python.exe" C:/Users/SKDD/_remote_killcmd.py')
print(out)
print('ERR', err[:400])
