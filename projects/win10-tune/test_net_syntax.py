# -*- coding: utf-8 -*-
"""定位 net user / net share 的语法错误（非管理员也能看出语法错，权限错是另一回事）"""
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass


def show(label, args):
    cmdline = subprocess.list2cmdline(args)
    p = subprocess.run(args, capture_output=True, text=True, encoding='gbk', errors='replace')
    out = ((p.stdout or '') + (p.stderr or '')).strip().replace('\r\n', ' | ')
    print('--- %s' % label)
    print('    argv  : %s' % args)
    print('    实际命令行: %s' % cmdline)
    print('    rc=%s  ->  %s' % (p.returncode, out[:220]))
    print()


print('=' * 70)
print('net user 各种写法')
print('=' * 70)
show('A 带引号 comment（当前脚本的写法）',
     ['net', 'user', 'WBT1', '12345678', '/add', '/comment', 'SMB 共享账户'])
show('B comment 无空格', ['net', 'user', 'WBT1', '12345678', '/add', '/comment', 'SMB'])
show('C 不要 comment', ['net', 'user', 'WBT1', '12345678', '/add'])
show('D 无密码', ['net', 'user', 'WBT1', '/add', '/comment', 'SMB'])

print('=' * 70)
print('net share 各种写法')
print('=' * 70)
show('E /grant 只给用户（现有共享）', ['net', 'share', 'D', '/grant:CMCC,change'])
show('F /grant:用户,权限 带逗号', ['net', 'share', 'D', '/grant:CMCC,CHANGE'])
show('G 只查询', ['net', 'share', 'D'])
show('H /grant 用 = 形式', ['net', 'share', 'D', '/grant:CMCC,full'])

print('=' * 70)
print('net helpmsg 对照')
print('=' * 70)
for code in (3505, 3783):
    p = subprocess.run(['net', 'helpmsg', str(code)], capture_output=True, text=True,
                       encoding='gbk', errors='replace')
    print(code, '->', ((p.stdout or '') + (p.stderr or '')).strip().replace('\r\n', ' ')[:200])
