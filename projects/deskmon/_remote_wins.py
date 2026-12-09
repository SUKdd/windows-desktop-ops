import subprocess
ps = r"C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"
script = ("Get-Process | Where-Object { $_.MainWindowTitle -ne '' } | "
          "Select-Object Id,ProcessName,MainWindowTitle | Format-Table -AutoSize | "
          "Out-String -Width 220")
out = subprocess.run([ps, "-NoProfile", "-Command", script], capture_output=True)
print(out.stdout.decode("gbk", "replace"))
