# -*- coding: utf-8 -*-
"""把运行时部署到 %LOCALAPPDATA%\\DeskMon，装好开机自启，并用 WMI 立刻拉起（不被本进程树回收）。"""
import os, shutil, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser('~')
LOCALAPPDATA = os.environ.get('LOCALAPPDATA') or os.path.join(HOME, 'AppData', 'Local')
APPDATA = os.environ.get('APPDATA') or os.path.join(HOME, 'AppData', 'Roaming')
DEST = os.path.join(LOCALAPPDATA, 'DeskMon')
PY = r'C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\python.exe'
STARTUP = os.path.join(APPDATA, r'Microsoft\Windows\Start Menu\Programs\Startup')
AIDA64 = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.exe'

os.makedirs(os.path.join(DEST, '_keys'), exist_ok=True)
os.makedirs(os.path.join(DEST, '_logs'), exist_ok=True)
for f in ('deskmon_server.py', 'deskmon_tunnel.py', 'weather_service.py',
          'weather_advice.py', 'display_wake.py'):
    shutil.copy2(os.path.join(HERE, f), os.path.join(DEST, f))
for f in ('id_wb', 'id_wb.pub', 'known_hosts'):
    src = os.path.join(HERE, '_keys', f)
    if os.path.exists(src):
        shutil.copy2(src, os.path.join(DEST, '_keys', f))

# 用 cmd 包一层，把 stdout/stderr 落盘，出问题能查
for name, script, log in (('_run_server.cmd', 'deskmon_server.py', 'server'),
                          ('_run_tunnel.cmd', 'deskmon_tunnel.py', 'tunnel')):
    with open(os.path.join(DEST, name), 'w', encoding='gbk', newline='\r\n') as f:
        f.write('@echo off\r\n')
        f.write('cd /d "%~dp0"\r\n')
        f.write('echo ===== start %s =====\r\n' % script)
        f.write('"%s" "%s" >> "_logs\\%s.log" 2>&1\r\n' % (PY, script, log))
        f.write('echo ===== exit %%errorlevel%% =====\r\n')

vbs = ('Set sh = CreateObject("WScript.Shell")\r\n'
       'Set fso = CreateObject("Scripting.FileSystemObject")\r\n'
       'sh.CurrentDirectory = "{d}"\r\n'
       'sh.Run """{d}\\_run_server.cmd""", 0, False\r\n'
       'WScript.Sleep 1500\r\n'
       'sh.Run """{d}\\_run_tunnel.cmd""", 0, False\r\n'
       '\r\n'
       "' DeskMon reads from AIDA64; no AIDA64 = no data on the laptop.\r\n"
       "' Started here so the dashboard works right after a reboot.\r\n"
       'aida = "{a}"\r\n'
       'If fso.FileExists(aida) Then\r\n'
       '    WScript.Sleep 3000\r\n'
       '    sh.Run """" & aida & """", 1, False\r\n'
       'End If\r\n').format(d=DEST, a=AIDA64)
with open(os.path.join(DEST, 'start_deskmon.vbs'), 'w', encoding='ascii') as f:
    f.write(vbs)
shutil.copy2(os.path.join(DEST, 'start_deskmon.vbs'), os.path.join(STARTUP, 'DeskMon.vbs'))

print('部署目录 :', DEST)
print('自启项   :', os.path.join(STARTUP, 'DeskMon.vbs'))


import base64


def ps(cmd, timeout=90):
    """用 -EncodedCommand 传命令，彻底绕开引号/中文转义问题。"""
    b64 = base64.b64encode(cmd.encode('utf-16-le')).decode('ascii')
    r = subprocess.run(['powershell', '-NoProfile', '-EncodedCommand', b64],
                       capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace') + r.stderr.decode('gbk', 'replace')).strip()


def wmi_run(cmdline):
    """通过 WMI 创建进程：父进程是 WmiPrvSE，不会被本次命令的进程树回收。"""
    return ps("Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
              "-Arguments @{CommandLine='%s'} | Select-Object ProcessId,ReturnValue | ConvertTo-Json -Compress"
              % cmdline)


print('--- 清理旧实例 ---')
print(ps("Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | "
         "Where-Object { $_.CommandLine -like '*deskmon_*' } | "
         "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $_.ProcessId }"))
time.sleep(1)

for script in ('_run_server.cmd', '_run_tunnel.cmd'):
    print('启动 %-18s -> %s' % (script, wmi_run('cmd.exe /c "' + os.path.join(DEST, script) + '"')))
    time.sleep(2)

time.sleep(3)
print('--- 运行中的 DeskMon 进程 ---')
print(ps("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
         "Where-Object { $_.CommandLine -like '*deskmon_*' } | "
         "Select-Object ProcessId,CommandLine | Format-List | Out-String"))
print('--- 端口 8777 ---')
print(ps("(Get-NetTCPConnection -State Listen -LocalPort 8777 -ErrorAction SilentlyContinue | "
         "Select-Object LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize | Out-String)"))
