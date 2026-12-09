import json, subprocess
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
