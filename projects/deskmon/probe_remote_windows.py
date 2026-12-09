# -*- coding: utf-8 -*-
"""List visible top-level windows on the laptop so a stray window can be named."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import show_on_laptop as s

REMOTE = r'''import subprocess
ps = r"C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"
script = ("Get-Process | Where-Object { $_.MainWindowTitle -ne '' } | "
          "Select-Object Id,ProcessName,MainWindowTitle | Format-Table -AutoSize | "
          "Out-String -Width 220")
out = subprocess.run([ps, "-NoProfile", "-Command", script], capture_output=True)
print(out.stdout.decode("gbk", "replace"))
'''

local = str(pathlib.Path(__file__).resolve().parent / '_remote_wins.py')
with open(local, 'w', encoding='utf-8') as handle:
    handle.write(REMOTE)

assert s.push(local, 'C:/Users/SKDD/_remote_wins.py')[2] == 0
out, err, rc = s.ssh('& "C:/Program Files/Python312/python.exe" C:/Users/SKDD/_remote_wins.py')
print(out)
print('ERR', err[:400])
