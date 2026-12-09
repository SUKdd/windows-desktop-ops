# -*- coding: utf-8 -*-
"""
轮换 SSH 密钥（旧私钥曾经躺在共享目录里，视同已泄露）。

做四件事：
  1. 生成新 ed25519 密钥对到 _keys\\（只在本地，绝不同步到共享）
  2. 给私钥收紧 ACL（Windows OpenSSH 会拒绝"对所有人可读"的私钥）
  3. 把 enable_ssh.ps1 里硬编码的 $PUBKEY 换成新的
  4. 把旧的 ssh\\id_wb 移到 ssh\\_old\\ 存档（不删，以防万一）
"""
import io, os, re, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
KEYDIR = os.path.join(HERE, '_keys')
KEY = os.path.join(KEYDIR, 'id_wb')
OLD = os.path.join(HERE, 'ssh', 'id_wb')
PS1 = os.path.join(HERE, 'enable_ssh.ps1')

os.makedirs(KEYDIR, exist_ok=True)

# ---- 1. 生成新密钥 ----
if os.path.exists(KEY):
    os.remove(KEY)
if os.path.exists(KEY + '.pub'):
    os.remove(KEY + '.pub')

r = subprocess.run(['ssh-keygen', '-t', 'ed25519', '-f', KEY, '-N', '',
                    '-C', 'workbuddy-ai-remote'],
                   capture_output=True, text=True)
print('ssh-keygen rc =', r.returncode)
if r.returncode != 0:
    print(r.stdout, r.stderr)
    sys.exit(1)

pub = io.open(KEY + '.pub', encoding='utf-8').read().strip()
print('新公钥:', pub)

# ---- 2. 收紧私钥权限 ----
# 先断继承（去掉 Everyone / Users），再只授权当前用户 + SYSTEM + Administrators
user = os.environ.get('USERNAME', '')
for args in (
    ['icacls', KEY, '/inheritance:r'],
    ['icacls', KEY, '/grant:r', '%s:F' % user, '/grant:r', 'SYSTEM:F',
     '/grant:r', 'Administrators:F'],
):
    r2 = subprocess.run(args, capture_output=True, text=True)
    print(' '.join(args[:2]), '->', (r2.stdout or r2.stderr or '').strip()[:120])

print()
print('=== 新私钥 ACL ===')
print(subprocess.run(['icacls', KEY], capture_output=True, text=True).stdout)

# ---- 3. 更新 enable_ssh.ps1 里的公钥 ----
src = io.open(PS1, encoding='utf-8-sig').read()
m = re.search(r"^\$PUBKEY\s*=\s*'[^']*'", src, re.M)
if not m:
    print('!! 在 enable_ssh.ps1 里没找到 $PUBKEY，需要手工改')
else:
    old_line = m.group(0)
    new_line = "$PUBKEY = '%s'" % pub
    src = src.replace(old_line, new_line)
    io.open(PS1, 'w', encoding='utf-8-sig', newline='\r\n').write(src)
    print('已更新 $PUBKEY')
    print('   旧:', old_line[:70], '...')
    print('   新:', new_line[:70], '...')

# ---- 4. 旧私钥挪走存档 ----
if os.path.exists(OLD):
    arch = os.path.join(HERE, 'ssh', '_old')
    os.makedirs(arch, exist_ok=True)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    shutil.move(OLD, os.path.join(arch, 'id_wb.%s' % stamp))
    print('旧私钥已挪到 ssh\\_old\\id_wb.%s（本地，不会同步出去）' % stamp)
if os.path.exists(OLD + '.pub'):
    os.remove(OLD + '.pub')

print()
print('新私钥路径:', KEY)
