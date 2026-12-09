# -*- coding: utf-8 -*-
"""在笔记本上走真实 PTY 跑终端看板，验证渲染（这次按 UTF-8 解码）。"""
import os, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = os.path.join(HERE, '_keys', 'id_wb')
HOST = 'SKDD@192.168.5.184'
REMOTE_TUI = r'C:\Users\SKDD\DeskMon\deskmon_tui.py'
REMOTE_BAT = r'C:\Users\SKDD\_tui_frames.bat'

BAT = r'''@echo off
chcp 65001 >nul 2>&1
color 0A
set PYTHONIOENCODING=utf-8
"C:\Program Files\Python312\python.exe" "C:\Users\SKDD\DeskMon\deskmon_tui.py" --size 150x48 --frames 3 --interval 0.5
'''

with open(os.path.join(HERE, '_tui_frames.bat'), 'w', encoding='gbk', newline='\r\n') as f:
    f.write(BAT)


def run(args, timeout=240, binary=False):
    r = subprocess.run(args, capture_output=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
    if binary:
        return r.stdout, r.stderr, r.returncode
    return (r.stdout.decode('utf-8', 'replace').strip(),
            r.stderr.decode('utf-8', 'replace').strip(), r.returncode)


SSH_OPTS = ['-i', KEY, '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15',
            '-o', 'StrictHostKeyChecking=no', '-o', 'UserKnownHostsFile=NUL']

print('--- 1) 推送最新 deskmon_tui.py ---')
o, e, rc = run(['scp'] + SSH_OPTS + [os.path.join(HERE, 'deskmon_tui.py'),
                                     '%s:%s' % (HOST, REMOTE_TUI.replace('\\', '/'))])
print('rc =', rc, e[:200])

print('--- 2) 推送 frames 批处理 ---')
o, e, rc = run(['scp'] + SSH_OPTS + [os.path.join(HERE, '_tui_frames.bat'),
                                     '%s:%s' % (HOST, REMOTE_BAT.replace('\\', '/'))])
print('rc =', rc, e[:200])

print('\n--- 3) 走真实 PTY 跑 3 帧 ---')
out, err, rc = run(['ssh', '-tt'] + SSH_OPTS + [HOST, 'cmd /c ' + REMOTE_BAT], binary=True)
print('ssh rc =', rc, ' 收到字节 =', len(out))
if err:
    print('[stderr]', err.decode('utf-8', 'replace')[:300])

txt = out.decode('utf-8', 'replace')

# 统计帧数：每帧以 ESC[H 开头
frames = txt.split('\033[H')
print('帧数 =', len(frames) - 1)
print('是否包含 VT 定位序列 =', '\033[H' in txt)
print('是否包含擦行序列 =', '\033[K' in txt)
print('是否包含隐藏光标 =', '\033[?25l' in txt)

ANSI_RE = re.compile(r'\033\[[0-9;?]*[a-zA-Z]')
last = frames[-1] if len(frames) > 1 else txt
plain = ANSI_RE.sub('', last).replace('\r', '')
print('\n--- 最后一帧（已去色，宽度按显示宽度算）---')
for ln in plain.split('\n'):
    if ln.strip():
        print(ln)

print('\n--- 颜色转义统计 ---')
for code, name in (('92', '亮绿'), ('96', '亮青'), ('93', '亮黄'), ('91', '亮红'), ('2', '暗')):
    print('  ESC[%sm (%s) 出现 %d 次' % (code, name, txt.count('\033[' + code + 'm')))

print('\n--- 4) 清理 ---')
run(['ssh'] + SSH_OPTS + [HOST, r'cmd /c del "C:\Users\SKDD\_tui_frames.bat"'])
print('(ok)')
