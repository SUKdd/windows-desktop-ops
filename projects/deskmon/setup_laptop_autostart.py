# -*- coding: utf-8 -*-
"""Give the laptop its own logon autostart for the dashboard.

Until now the GUI only appeared when this workspace launched it through a
temporary scheduled task, so a reboot of the laptop meant no dashboard. This
installs a Startup entry, mirroring what the desktop already has.

Only two files are touched, both under the user's own profile:
  C:\\Users\\SKDD\\DeskMon\\start_deskmon_gui.vbs
  ...\\Startup\\DeskMon.vbs
"""
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_on_laptop as s

VBS = r'''Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
py  = "C:\Program Files\Python312\pythonw.exe"
gui = "C:\Users\SKDD\DeskMon\deskmon_gui.py"
' pythonw keeps the console hidden; window style 0 hides the shell itself.
If fso.FileExists(py) And fso.FileExists(gui) Then
    sh.Run """" & py & """ """ & gui & """", 0, False
End If
'''

STARTUP = r'C:\Users\SKDD\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup'
R_VBS = r'C:\Users\SKDD\DeskMon\start_deskmon_gui.vbs'
TASK = 'DeskMonAutostartTest'


def main():
    local = HERE / '_start_deskmon_gui.vbs'
    local.write_text(VBS, encoding='ascii', newline='\r\n')

    assert s.push(str(local), '/C:/Users/SKDD/DeskMon/start_deskmon_gui.vbs')[2] == 0
    out, err, rc = s.ssh('cmd /c copy /y "%s" "%s\\DeskMon.vbs"' % (R_VBS, STARTUP))
    print('install rc =', rc, (out or err).strip()[:120])
    assert rc == 0, (out, err)

    out, err, rc = s.ssh('cmd /c dir "%s\\DeskMon.vbs"' % STARTUP)
    print('startup entry:', (out or err).strip()[:200])
    assert 'DeskMon.vbs' in out, (out, err)

    # Prove the entry actually launches the dashboard: kill the current one,
    # run the same script the way logon would, then look for the process.
    s.close_all()
    s.ssh('cmd /c schtasks /delete /tn %s /f' % TASK)
    out, err, rc = s.ssh('cmd /c schtasks /create /tn %s /tr "wscript.exe \\"%s\\"" '
                         '/sc once /st 00:00 /f /it' % (TASK, R_VBS))
    print('test task rc =', rc, (out or err).strip()[:120])
    assert rc == 0, (out, err)
    s.ssh('cmd /c schtasks /run /tn %s' % TASK)
    time.sleep(8)

    out, err, rc = s.ssh('& "C:/Program Files/Python312/python.exe" '
                         'C:/Users/SKDD/_remote_procs.py')
    print('processes after autostart run:')
    print(out.strip()[:400])
    s.ssh('cmd /c schtasks /delete /tn %s /f' % TASK)

    ok = 'deskmon_gui.py' in out
    print('AUTOSTART:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
