# -*- coding: utf-8 -*-
"""
局域网共享一键修复（本机执行版）—— 纯 Python，不依赖 PowerShell
--------------------------------------------------------------------
作用：把本机配置成"手机 / Win10 / Win11 都能访问"的共享主机。

做这些事：
  1. 建一个带密码的专用共享账户 smbuser（并重置为已知密码）
  2. 给所有自定义共享授予 smbuser 读写 + Everyone 读取
  3. 补 NTFS 权限
  4. 网络发现相关服务设为自动并启动
  5. 防火墙显式放行 445 / 139 / 137-138 / 5355（限本地子网）
  6. 放宽 SMB 签名与加密要求（兼容手机和老设备）
  7. 允许空密码网络登录（让 Guest 这条老路也能用）

权限：需要管理员。脚本会自己弹 UAC 提权，提权后的实例把结果写进
      _fix_log.txt，父进程等待 _fix_done.txt 出现。
"""

import ctypes
import ctypes.wintypes as wt
import atexit
import os
import subprocess
import sys
import time
import winreg

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, '_fix_log.txt')
DONE = os.path.join(HERE, '_fix_done.txt')

USER = 'CMCC'
PASS = '<手机号>'

# =====================================================================
# 提权判断 / 自提权
# =====================================================================
def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


if not is_admin():
    print('当前非管理员，正在弹出 UAC 申请提权（请在弹窗点「是」）...')
    try:
        os.remove(DONE)
    except OSError:
        pass
    params = '"%s"' % os.path.abspath(__file__)
    r = ctypes.windll.shell32.ShellExecuteW(None, 'runas', sys.executable, params, None, 1)
    if r <= 32:
        print('提权失败（UAC 被拒绝或无法弹窗），错误码:', r)
        sys.exit(2)
    if '--wait' not in sys.argv:
        print('已发起提权请求。请在 UAC 弹窗上点「是」，之后我来检查日志。')
        sys.exit(0)

    # 父进程等待子进程完成
    print('已发起提权，等待完成（最多 180 秒）...')
    for _ in range(180):
        if os.path.exists(DONE):
            break
        time.sleep(1)
    print('=' * 62)
    if os.path.exists(LOG):
        with open(LOG, 'r', encoding='utf-8', errors='replace') as f:
            print(f.read())
    else:
        print('未拿到日志：UAC 可能被取消，或提权进程未运行。')
    sys.exit(0)

# =====================================================================
# 以下为提权后执行
# =====================================================================
_lines = []


def _flush():
    """无论如何都把日志和完成标记落盘"""
    try:
        with open(LOG, 'w', encoding='utf-8') as f:
            f.write('\n'.join(_lines))
        with open(DONE, 'w', encoding='utf-8') as f:
            f.write('done')
    except Exception:
        pass


atexit.register(_flush)


def _excepthook(t, v, tb):
    import traceback
    _lines.append('')
    _lines.append('!!!!!! 脚本异常终止 !!!!!!')
    _lines.append(''.join(traceback.format_exception(t, v, tb)))
    _flush()


sys.excepthook = _excepthook


def log(msg):
    _lines.append(msg)
    print(msg)


def run(cmd, shell=False, timeout=90):
    """执行命令。带超时，避免 icacls 解析不存在的账户名时无限卡住。"""
    try:
        p = subprocess.run(cmd, shell=shell, capture_output=True, text=True,
                           encoding='gbk', errors='replace', timeout=timeout)
        out = ((p.stdout or '') + (p.stderr or '')).strip()
        return p.returncode, out
    except subprocess.TimeoutExpired:
        return -9, '超时(>%ss): %s' % (timeout, ' '.join(cmd) if isinstance(cmd, list) else cmd)
    except Exception as e:
        return -1, str(e)


def flat(s):
    """把多行命令输出压成一行，方便写进日志"""
    return ' '.join((s or '').split())


def head(t):
    log('')
    log('=' * 62)
    log('  ' + t)
    log('=' * 62)


log('局域网共享一键修复 —— 本机执行')
log('时间: %s' % time.strftime('%Y-%m-%d %H:%M:%S'))
log('主机: %s' % os.environ.get('COMPUTERNAME', '?'))

# ---------------------------------------------------------------------
# 1. 专用账户
# ---------------------------------------------------------------------
head('1. 账户准备')
# 注意：net user 的 /fullname、/comment 都必须带冒号，写成 "/comment 文本" 会报 3505
acct_ok = False
rc, out = run(['net', 'user', USER, PASS, '/add',
               '/fullname:共享账户', '/comment:局域网共享专用',
               '/passwordchg:no', '/expires:never'])
if rc == 0:
    log('[OK] 已创建本地账户 %s' % USER)
    acct_ok = True
else:
    low = out.lower()
    if '1379' in out or '1378' in out or '已存在' in out or 'already exists' in low:
        rc2, out2 = run(['net', 'user', USER, PASS])
        if rc2 == 0:
            log('[OK] 账户 %s 已存在，密码已重置' % USER)
            acct_ok = True
        else:
            log('[!!] 重置密码失败: %s' % flat(out2))
    elif '2245' in out or '2224' in out or '密码' in out or 'password' in low:
        log('[!!] 密码不符合本机策略: %s' % flat(out))
        log('     -> 请换更复杂的密码，或先放宽本机密码策略（secpol.msc）')
    else:
        log('[!!] 创建账户失败: %s' % flat(out))

if acct_ok:
    rc, out = run(['net', 'localgroup', 'Users', USER, '/add'])
    if rc == 0:
        log('[OK] %s 已加入 Users 组（非管理员）' % USER)
    elif '1378' in out or '已存在' in out or '已经是' in out:
        log('[--] %s 已在 Users 组中' % USER)
    else:
        log('[--] 加入 Users 组: %s' % flat(out))

ACCT = '%s\\%s' % (os.environ.get('COMPUTERNAME', '.'), USER)

# ---------------------------------------------------------------------
# 2. 枚举共享
# ---------------------------------------------------------------------
head('2. 枚举本机共享')

netapi32 = ctypes.WinDLL('netapi32', use_last_error=True)


class SHARE_INFO_2(ctypes.Structure):
    _fields_ = [
        ('shi2_netname', wt.LPWSTR),
        ('shi2_type', wt.DWORD),
        ('shi2_remark', wt.LPWSTR),
        ('shi2_permissions', wt.DWORD),
        ('shi2_max_uses', wt.DWORD),
        ('shi2_current_uses', wt.DWORD),
        ('shi2_path', wt.LPWSTR),
        ('shi2_passwd', wt.LPWSTR),
    ]


netapi32.NetShareEnum.argtypes = [
    wt.LPWSTR, wt.DWORD,
    ctypes.POINTER(ctypes.c_void_p), wt.DWORD,
    ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD), ctypes.POINTER(wt.DWORD),
]
netapi32.NetShareEnum.restype = wt.DWORD
netapi32.NetApiBufferFree.argtypes = [ctypes.c_void_p]
netapi32.NetApiBufferFree.restype = wt.DWORD

shares = []
buf = ctypes.c_void_p()
read = wt.DWORD()
total = wt.DWORD()
resume = wt.DWORD()
ret = netapi32.NetShareEnum(None, 2, ctypes.byref(buf), 0xFFFFFFFF,
                            ctypes.byref(read), ctypes.byref(total), ctypes.byref(resume))
if ret == 0 and buf:
    arr = ctypes.cast(buf, ctypes.POINTER(SHARE_INFO_2))
    for i in range(read.value):
        name = arr[i].shi2_netname or ''
        path = arr[i].shi2_path or ''
        stype = arr[i].shi2_type
        # 只保留磁盘共享（type 0 或 0x80000000 位），跳过 IPC/打印机/默认$
        if name.endswith('$') or name.upper() == 'IPC$':
            continue
        if not (stype == 0 or (stype & 0x80000000)):
            continue
        shares.append((name, path))
    netapi32.NetApiBufferFree(buf)

if not shares:
    log('本机没有自定义共享（只有默认 $ 共享）。')
else:
    for n, p in shares:
        log('  共享: %-20s -> %s' % (n, p))

# ---------------------------------------------------------------------
# 3. 授权
# ---------------------------------------------------------------------
head('3. 给共享授权（%s=读写，Everyone=读取）' % USER)
sensitive = []
for n, p in shares:
    pl = (p or '').lower()
    is_sens = (pl.startswith('c:\\users') or pl.startswith('c:\\windows')
               or len(pl) <= 3)
    if is_sens:
        sensitive.append((n, p))

    if not acct_ok:
        log('[!!] 账户未建成功 -> 跳过全部共享授权（否则 icacls 会卡很久）')
        break

    if not p:
        log('[--] 共享 %s 没有路径，跳过' % n)
        continue

    # 注意：net share 的 /grant 必须写成 "共享名=路径" 形式，写成 "共享名 /grant:.." 会报 3505
    spec = '%s=%s' % (n, p)

    rc, out = run(['net', 'share', spec, '/grant:%s,change' % ACCT])
    log('[%s] 共享权限 %s -> %s' % ('OK' if rc == 0 else '!!', n,
                                    '%s:读写' % USER if rc == 0 else flat(out)))

    rc, out = run(['net', 'share', spec, '/grant:Everyone,read'])
    log('[%s] 共享权限 %s -> Everyone:读取' % ('OK' if rc == 0 else '--', n))

    if os.path.isdir(p):
        rc, out = run(['icacls', p, '/grant', '%s:(OI)(CI)(M)' % ACCT, '/C', '/Q'])
        log('[%s] NTFS 权限 %s' % ('OK' if rc == 0 else '--', p))
        rc, out = run(['icacls', p, '/grant', '*S-1-1-0:(OI)(CI)(RX)', '/C', '/Q'])
        log('[%s] NTFS 权限 Everyone 读取 %s' % ('OK' if rc == 0 else '--', p))

if sensitive:
    log('')
    log('[警告] 以下共享路径较敏感，建议你确认是否真的需要对外共享：')
    for n, p in sensitive:
        log('        %s -> %s' % (n, p))

# ---------------------------------------------------------------------
# 4. 服务
# ---------------------------------------------------------------------
head('4. 网络发现相关服务')
for svc in ['fdPHost', 'FDResPub', 'SSDPSRV', 'upnphost', 'lmhosts',
            'LanmanServer', 'LanmanWorkstation']:
    rc, out = run(['sc', 'config', svc, 'start=', 'auto'])
    ok = rc == 0
    run(['sc', 'start', svc])
    log('[%s] %s -> 自动启动' % ('OK' if ok else '--', svc))

# ---------------------------------------------------------------------
# 5. 防火墙
# ---------------------------------------------------------------------
head('5. 防火墙放行（限本地子网）')
rules = [
    ('LAN-SMB-445-Allow', 'in', 'allow', 'TCP', '445'),
    ('LAN-SMB-139-Allow', 'in', 'allow', 'TCP', '139'),
    ('LAN-NetBIOS-137-138', 'in', 'allow', 'UDP', '137,138'),
    ('LAN-LLMNR-5355', 'in', 'allow', 'UDP', '5355'),
]
for name, d, a, proto, ports in rules:
    run(['netsh', 'advfirewall', 'firewall', 'delete', 'rule', 'name=%s' % name])
    rc, out = run(['netsh', 'advfirewall', 'firewall', 'add', 'rule',
                   'name=%s' % name, 'dir=%s' % d, 'action=%s' % a,
                   'protocol=%s' % proto, 'localport=%s' % ports,
                   'remoteip=localsubnet'])
    log('[%s] %s (%s %s)' % ('OK' if rc == 0 else '!!', name, proto, ports))

# 同时启用系统内置的"文件和打印机共享"规则组（中英文名都试）
for grp in ['文件和打印机共享', 'File and Printer Sharing']:
    rc, out = run(['netsh', 'advfirewall', 'firewall', 'set', 'rule',
                   'group=%s' % grp, 'new', 'enable=Yes'])
    if rc == 0:
        log('[OK] 已启用内置规则组: %s' % grp)

# ---------------------------------------------------------------------
# 6. 注册表：SMB 兼容性 + 允许空密码网络登录
# ---------------------------------------------------------------------
head('6. SMB 兼容性设置')

HKLM = winreg.HKEY_LOCAL_MACHINE
LW = r'SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters'
LS = r'SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters'
LSA = r'SYSTEM\CurrentControlSet\Control\Lsa'
POLW = r'SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation'


def setval(path, name, value, typ=winreg.REG_DWORD):
    try:
        with winreg.CreateKeyEx(HKLM, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, typ, value)
        return True
    except Exception as e:
        log('  [!!] 写 %s\\%s 失败: %s' % (path, name, e))
        return False


if setval(LW, 'RequireSecuritySignature', 0):
    log('[OK] 客户端: 不强制 SMB 签名')
if setval(LW, 'EnableSecuritySignature', 1):
    log('[OK] 客户端: 启用 SMB 签名（可选）')
if setval(LS, 'RequireSecuritySignature', 0):
    log('[OK] 服务端: 不强制 SMB 签名')
if setval(LS, 'EnableSecuritySignature', 0):
    log('[OK] 服务端: 关闭强制签名')
if setval(LSA, 'LimitBlankPasswordUse', 0):
    log('[OK] 允许空密码账户网络登录（Guest 这条路也能用）')
if setval(LSA, 'restrictanonymous', 0):
    log('[OK] restrictanonymous = 0')
if setval(LSA, 'everyoneincludesanonymous', 1):
    log('[OK] everyoneincludesanonymous = 1')
if setval(POLW, 'AllowInsecureGuestAuth', 1):
    log('[OK] 允许不安全的来宾登录')

# ---------------------------------------------------------------------
# 7. 重启共享服务
# ---------------------------------------------------------------------
head('7. 重启共享服务')
rc, out = run(['sc', 'stop', 'LanmanServer'])
time.sleep(2)
rc, out = run(['sc', 'start', 'LanmanServer'])
log('[%s] LanmanServer 重启' % ('OK' if rc == 0 else '--'))

# ---------------------------------------------------------------------
# 8. 自检：以 CMCC 身份真实连一次共享（这是手机将要走的路）
# ---------------------------------------------------------------------
head('8. 自检：用 %s 身份连一次共享' % USER)

lan_ip = None
rc, out = run(['ipconfig'])
for line in out.splitlines():
    if 'IPv4' in line and ':' in line:
        ip = line.split(':')[-1].strip()
        if ip and not ip.startswith(('127.', '169.254.', '192.168.')):
            lan_ip = ip
            break

if not acct_ok:
    log('[--] 账户未建成功，跳过自检')
elif not lan_ip:
    log('[--] 没找到局域网 IP，跳过自检')
elif not shares:
    log('[--] 没有共享可测，跳过自检')
else:
    tn, tp = shares[0]
    unc = r'\\%s\%s' % (lan_ip, tn)
    run(['net', 'use', unc, '/delete', '/y'])
    rc, out = run(['net', 'use', unc, PASS, '/user:%s' % ACCT])
    if rc == 0:
        log('[OK] 认证成功：%s 连上了 %s' % (ACCT, unc))
        wfile = os.path.join(unc, '_wb_write_test.txt')
        try:
            with open(wfile, 'w', encoding='utf-8') as f:
                f.write('ok')
            log('[OK] 写入测试通过 -> 是读写权限')
            try:
                os.remove(wfile)
            except OSError:
                pass
        except Exception as e:
            log('[--] 写入失败（可能只有读权限）: %s' % e)
        run(['net', 'use', unc, '/delete', '/y'])
        log('[OK] 已断开测试连接')
    else:
        log('[!!] 认证失败: %s' % flat(out))
        log('     -> 若报 1326/用户或密码错误，检查密码是否符合本机策略')
        log('     -> 若报 5/拒绝访问，说明共享权限没授上')

# ---------------------------------------------------------------------
# 汇总
# ---------------------------------------------------------------------
head('汇总 —— 请把下面这段发回去')

ips = []
rc, out = run(['ipconfig'])
for line in out.splitlines():
    if 'IPv4' in line and ':' in line:
        ip = line.split(':')[-1].strip()
        if ip and not ip.startswith(('127.', '169.254.')) and not ip.startswith('192.168.'):
            ips.append(ip)

log('')
log('  计算机名 : %s' % os.environ.get('COMPUTERNAME', '?'))
log('  本机 IP  : %s' % (', '.join(ips) if ips else '见 ipconfig'))
log('  登录账号 : %s' % ACCT)
log('  登录密码 : %s' % PASS)
log('  来宾备用 : 用户名 Guest / 密码留空')
log('')
log('  共享列表：')
for n, p in shares:
    log('    %-20s -> %s' % (n, p))
log('')
log('  手机上填：服务器 = 上面的 IP，用户名/密码 = 上面的账号')
log('  ⚠ 改完请【重启一次】这台电脑，效果最稳。')

with open(LOG, 'w', encoding='utf-8') as f:
    f.write('\n'.join(_lines))

with open(DONE, 'w', encoding='utf-8') as f:
    f.write('done')

print('')
print('全部完成。日志:', LOG)
