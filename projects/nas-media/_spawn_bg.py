import os
import subprocess
import time
import win32com.client

HERE = os.path.dirname(os.path.abspath(__file__))
PY = r'C:\ProgramData\anaconda3\python.exe'

cmd = '"%s" "%s" --quiet' % (PY, os.path.join(HERE, 'start_all.py'))
loc = win32com.client.Dispatch('WbemScripting.SWbemLocator')
svc = loc.ConnectServer('.', 'root\\cimv2')
cls = svc.Get('Win32_Process')
inp = cls.Methods_('Create').InParameters.SpawnInstance_()
inp.Properties_.Item('CommandLine').Value = cmd
inp.Properties_.Item('CurrentDirectory').Value = HERE
out = svc.ExecMethod('Win32_Process', 'Create', inp)
rc = out.ReturnValue
pid = out.ProcessId
print('WMI 启动 rc=%s pid=%s' % (rc, pid))

for i in range(30):
    time.sleep(1)
    import socket
    s = socket.socket()
    s.settimeout(0.5)
    if s.connect_ex(('127.0.0.1', 8899)) == 0:
        s.close()
        print('第 %d 秒：8899 已监听' % (i + 1))
        break
    s.close()
else:
    print('超时未监听，看 nas\\server.log')

time.sleep(4)
for f in ('server.log', 'tunnel.log'):
    p = os.path.join(HERE, f)
    if os.path.exists(p):
        print('--- %s (尾部) ---' % f)
        print(open(p, encoding='utf-8', errors='replace').read()[-600:])
