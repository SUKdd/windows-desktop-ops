import sys, subprocess, ctypes, winreg

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

def run(cmd, enc='utf-8', limit=None):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           encoding=enc, errors='replace')
        out = (p.stdout or '') + (p.stderr or '')
    except Exception as e:
        out = f'ERR {e}'
    if limit:
        out = '\n'.join(out.splitlines()[:limit])
    return out.strip()

HKLM = winreg.HKEY_LOCAL_MACHINE

def rd(hive, path, name):
    try:
        with winreg.OpenKey(hive, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except FileNotFoundError:
        return '<不存在>'
    except PermissionError:
        return '<无权限>'
    except Exception as e:
        return f'<失败:{e}>'

print('=' * 60)
print('A. 权限检测')
print('=' * 60)
print('当前进程是否管理员 :', bool(ctypes.windll.shell32.IsUserAnAdmin()))
try:
    import getpass
    print('当前用户           :', getpass.getuser())
except Exception:
    pass

# 测试能否写 HKLM（只写一个无害的临时值再删掉）
TESTKEY = r'SOFTWARE\__wb_write_test__'
try:
    k = winreg.CreateKey(HKLM, TESTKEY)
    winreg.SetValueEx(k, 'x', 0, winreg.REG_DWORD, 1)
    winreg.CloseKey(k)
    winreg.DeleteKey(HKLM, TESTKEY)
    print('HKLM 写入权限      : 有')
except Exception as e:
    print('HKLM 写入权限      : 无 ->', e)

print()
print('=' * 60)
print('B. 防火墙状态（重读，UTF-8）')
print('=' * 60)
print(run('netsh advfirewall show allprofiles state', enc='utf-8', limit=30))

print()
print('=' * 60)
print('C. 文件和打印机共享 / SMB 入站规则')
print('=' * 60)
r = run('netsh advfirewall firewall show rule name=all dir=in verbose', enc='utf-8')
blocks = []
buf = []
for ln in r.splitlines():
    s = ln.strip()
    if s.startswith('Rule Name') or s.startswith('规则名称'):
        buf = [ln]
    elif buf:
        buf.append(ln)
        if s == '':
            j = '\n'.join(buf)
            if ('445' in j) or ('SMB' in j.upper()) or ('共享' in j) or ('文件和打印机' in j):
                blocks.append(j.strip())
            buf = []
for b in blocks[:12]:
    # 只打印关键行
    keep = []
    for ln in b.splitlines():
        if any(k in ln for k in ('Rule Name', '规则名称', 'Enabled', '已启用', 'Direction', '方向',
                                 'Profiles', '配置文件', 'LocalPort', '本地端口', 'Action', '操作')):
            keep.append(ln.strip())
    print(' | '.join(keep))
    print('-' * 50)
if not blocks:
    print('(未匹配到 SMB/445 相关入站规则)')

print()
print('=' * 60)
print('D. 共享权限 (net share <名>)')
print('=' * 60)
for sh in ['share', 'Download', 'Users', 'Works', 'D']:
    print(f'--- {sh} ---')
    print(run(f'net share "{sh}"', enc='gbk', limit=14))

print()
print('=' * 60)
print('E. SMB 签名 / 加密 相关注册表')
print('=' * 60)
LS = r'SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters'
LW = r'SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters'
POLS = r'SOFTWARE\Policies\Microsoft\Windows\LanmanServer'
POLW = r'SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation'
print('服务端 RequireSecuritySignature :', rd(HKLM, LS, 'RequireSecuritySignature'))
print('服务端 EnableSecuritySignature  :', rd(HKLM, LS, 'EnableSecuritySignature'))
print('服务端 EncryptData              :', rd(HKLM, LS, 'EncryptData'))
print('客户端 RequireSecuritySignature :', rd(HKLM, LW, 'RequireSecuritySignature'))
print('客户端 EnableSecuritySignature  :', rd(HKLM, LW, 'EnableSecuritySignature'))
print('策略 RequireSecuritySignature   :', rd(HKLM, POLS, 'RequireSecuritySignature'))
print('策略 客户端签名                 :', rd(HKLM, POLW, 'RequireSecuritySignature'))

print()
print('=' * 60)
print('F. 来宾相关安全策略')
print('=' * 60)
LSA = r'SYSTEM\CurrentControlSet\Control\Lsa'
print('LimitBlankPasswordUse        :', rd(HKLM, LSA, 'LimitBlankPasswordUse'))
print('LmCompatibilityLevel         :', rd(HKLM, LSA, 'LmCompatibilityLevel'))
print('NoLmHash                     :', rd(HKLM, LSA, 'NoLmHash'))
print('restrictanonymous            :', rd(HKLM, LSA, 'restrictanonymous'))
print('restrictanonymoussam         :', rd(HKLM, LSA, 'restrictanonymoussam'))
print('ForceGuest                   :', rd(HKLM, LSA, 'ForceGuest'))
print()
print('--- 导出本地安全策略(secedit) ---')
out = run('secedit /export /cfg "%TEMP%\\wb_sec.inf" /quiet && type "%TEMP%\\wb_sec.inf"', enc='gbk')
if 'ERR' in out or '拒绝' in out or len(out) < 50:
    print('导出失败（需管理员）:', out[:200])
else:
    for ln in out.splitlines():
        if any(k in ln for k in ('DenyNetworkLogon', 'SeNetworkLogon', 'SeDenyNetwork',
                                 'NewGuestName', 'EnableGuestAccount', 'LSAAnonymousName')):
            print(' ', ln.strip())

print()
print('=' * 60)
print('G. 网络适配器 / IP 配置')
print('=' * 60)
print(run('ipconfig', enc='gbk', limit=40))
