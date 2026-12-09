import datetime, hashlib, subprocess
path = r"C:\Users\SKDD\DeskMon\deskmon_gui.py"
data = open(path, "rb").read()
print("gui md5", hashlib.md5(data).hexdigest(), len(data), "bytes")
print("gui mtime", datetime.datetime.fromtimestamp(__import__("os").path.getmtime(path)))
ps = r"C:\WINDOWS\System32\WindowsPowerShell\v1.0\powershell.exe"
script = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | "
          "Select-Object ProcessId,CreationDate,CommandLine | ConvertTo-Json -Compress")
out = subprocess.run([ps, "-NoProfile", "-Command", script], capture_output=True)
print("PROCS", out.stdout.decode("gbk", "replace").strip())
