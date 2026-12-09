# -*- coding: utf-8 -*-
"""验证修正后的写法是否语法正确（无管理员权限时，'拒绝访问'=语法通过）"""
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass


def show(label, args):
    p = subprocess.run(args, capture_output=True, text=True, encoding='gbk', errors='replace')
    out = ((p.stdout or '') + (p.stderr or '')).strip().replace('\r\n', ' | ')
    verdict = ''
    if '3505' in out or '选项数值不正确' in out:
        verdict = '  <-- 语法错'
    elif '拒绝访问' in out or '错误 5' in out:
        verdict = '  <-- 语法OK（仅权限不足）'
    elif '1379' in out or '已存在' in out:
        verdict = '  <-- 语法OK（对象已存在）'
    print('%-42s rc=%s%s' % (label, p.returncode, verdict))
    print('    %s' % out[:150])
    print()


print('=' * 70)
print('net user  —— /comment 加冒号')
print('=' * 70)
show('1) /comment:无空格', ['net', 'user', 'WBT1', '12345678', '/add', '/comment:SMB'])
show('2) /comment:带空格', ['net', 'user', 'WBT1', '12345678', '/add', '/comment:SMB 共享账户'])
show('3) 完整（fullname+comment+密码策略）',
     ['net', 'user', 'WBT1', '12345678', '/add',
      '/fullname:SMB 共享账户', '/comment:局域网共享专用',
      '/passwordchg:no', '/expires:never'])

print('=' * 70)
print('net share —— /grant 的正确形式')
print('=' * 70)
show('4) name=path /grant:user,perm', ['net', 'share', 'D=D:\\', '/grant:CMCC,change'])
show('5) name=path /grant:user,read', ['net', 'share', 'share=D:\\share', '/grant:CMCC,read'])
show('6) name=path 不带grant', ['net', 'share', 'D=D:\\'])

print('=' * 70)
print('7) 纯数字密码能否通过密码策略（用 net accounts 看策略）')
print('=' * 70)
p = subprocess.run(['net', 'accounts'], capture_output=True, text=True,
                   encoding='gbk', errors='replace')
print(((p.stdout or '') + (p.stderr or '')).strip())
