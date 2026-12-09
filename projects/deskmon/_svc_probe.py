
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
pathlib.Path(r"C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon\_svc_probe_result.txt").write_text("\n".join(out), encoding="utf-8")
