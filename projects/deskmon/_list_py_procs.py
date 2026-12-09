# -*- coding: utf-8 -*-
"""List local Python processes so the DeskMon service can be restarted cleanly."""
import subprocess

PS = r'C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe'
SCRIPT = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | "
          "Select-Object ProcessId,Name,CommandLine | Format-List")
out = subprocess.run([PS, '-NoProfile', '-Command', SCRIPT], capture_output=True)
print(out.stdout.decode('gbk', 'replace'))
print('STDERR:', out.stderr.decode('gbk', 'replace')[:400])
