# -*- coding: utf-8 -*-
"""Ask the laptop what is actually running and how fresh its GUI file is."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_on_laptop as s

REMOTE = r'''import datetime, hashlib, subprocess
path = r"C:\Users\SKDD\DeskMon\deskmon_gui.py"
data = open(path, "rb").read()
print("gui md5", hashlib.md5(data).hexdigest(), len(data), "bytes")
print("gui mtime", datetime.datetime.fromtimestamp(__import__("os").path.getmtime(path)))
ps = r"C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"
script = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | "
          "Select-Object ProcessId,CreationDate,CommandLine | ConvertTo-Json -Compress")
out = subprocess.run([ps, "-NoProfile", "-Command", script], capture_output=True)
print("PROCS", out.stdout.decode("gbk", "replace").strip())
'''

local = str(pathlib.Path(__file__).resolve().parent / '_remote_procs.py')
with open(local, 'w', encoding='utf-8') as handle:
    handle.write(REMOTE)

pushed = s.push(local, 'C:/Users/SKDD/_remote_procs.py')
assert pushed[2] == 0, pushed
out, err, rc = s.ssh('& "C:/Program Files/Python312/python.exe" C:/Users/SKDD/_remote_procs.py')
print('RC', rc)
print(out)
print('ERR', err[:600])
