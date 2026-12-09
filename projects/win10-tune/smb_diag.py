import sys, subprocess, winreg, platform, os

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

def run(cmd, limit=None):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           encoding='gbk', errors='replace')
        out = (p.stdout or '') + (p.stderr or '')
    except Exception as e:
        out = f'ERR {e}'
    if limit:
        out = '\n'.join(out.splitlines()[:limit])
    return out.strip()

def rd(hive, path, name):
    try:
        with winreg.OpenKey(hive, path) as k:
            v, t = winreg.QueryValueEx(k, name)
            return v
    except FileNotFoundError:
        return '<不存在>'
    except PermissionError:
        return '<无权限>'
    except Exception as e:
        return f'<读取失败: {e}>'

HKLM = winreg.HKEY_LOCAL_MACHINE

print('=' * 60)
print('1. 主机 / 系统')
print('=' * 60)
print('主机名 :', platform.node())
print('系统   :', platform.platform())

print()
print('=' * 60)
print('2. 当前共享列表  (net share)')
print('=' * 60)
print(run('net share'))

print()
print('=' * 60)
print('3. 本地用户  (net user)')
print('=' * 60)
print(run('net user'))

print()
print('=' * 60)
print('4. 445 端口监听')
print('=' * 60)
print(run('netstat -ano | findstr ":445"', limit=8) or '(未监听 445)')

print()
print('=' * 60)
print('5. 防火墙各配置状态')
print('=' * 60)
print(run('netsh advfirewall show allprofiles state', limit=30))

print()
print('=' * 60)
print('6. SMB 相关入站防火墙规则')
print('=' * 60)
r = run('netsh advfirewall firewall show rule name=all dir=in verbose', limit=99999)
lines = r.splitlines()
hits = []
buf = []
for ln in lines:
    if ln.strip().startswith('规则名称') or ln.strip().startswith('Rule Name'):
        buf = [ln]
    elif buf:
        buf.append(ln)
        if ln.strip() == '':
            joined = '\n'.join(buf)
            if ('445' in joined) or ('SMB' in joined.upper()) or ('共享' in joined) or ('文件和打印机' in joined):
                hits.append(joined.strip())
            buf = []
for h in hits[:20]:
    print(h)
    print('-' * 40)
if not hits:
    print('(未匹配到 SMB/445 相关规则)')

print()
print('=' * 60)
print('7. 注册表关键项')
print('=' * 60)
LW  = r'SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters'
LS  = r'SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters'
POLW= r'SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation'
POLS= r'SOFTWARE\Policies\Microsoft\Windows\LanmanServer'
LSA = r'SYSTEM\CurrentControlSet\Control\Lsa'
print('AllowInsecureGuestAuth  [LanmanWorkstation] :', rd(HKLM, LW, 'AllowInsecureGuestAuth'))
print('AllowInsecureGuestAuth  [策略 GPO]        :', rd(HKLM, POLW, 'AllowInsecureGuestAuth'))
print('restrictanonymous       [Lsa]             :', rd(HKLM, LSA, 'restrictanonymous'))
print('everyoneincludesanonymous [Lsa]           :', rd(HKLM, LSA, 'everyoneincludesanonymous'))
print('RestrictNullSessAccess  [LanmanServer]    :', rd(HKLM, LS, 'RestrictNullSessAccess'))
print('AutoShareWks            [LanmanServer]    :', rd(HKLM, LS, 'AutoShareWks'))
print('SMB1 客户端 mrxsmb10 Start :', rd(HKLM, r'SYSTEM\CurrentControlSet\Services\mrxsmb10', 'Start'))
print('SMB1 服务端 srv1 Start     :', rd(HKLM, r'SYSTEM\CurrentControlSet\Services\Srv', 'Start'))
print('SMB 签名 require (LanmanServer):', rd(HKLM, LS, 'RequireSecuritySignature'))
print('SMB 签名 require (LanmanWorkstation):', rd(HKLM, LW, 'RequireSecuritySignature'))

print()
print('=' * 60)
print('8. 网络位置类别 (0=公用 1=专用 2=域)')
print('=' * 60)
try:
    base = r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\NetworkList\Profiles'
    with winreg.OpenKey(HKLM, base) as k:
        n = winreg.QueryInfoKey(k)[0]
        for i in range(n):
            sub = winreg.EnumKey(k, i)
            with winreg.OpenKey(k, sub) as sk:
                def g(nm):
                    try: return winreg.QueryValueEx(sk, nm)[0]
                    except Exception: return '?'
                cat = g('Category')
                nm  = g('ProfileName')
                m = {0: '公用 Public (共享会被拦)', 1: '专用 Private (正常)', 2: '域 Domain'}.get(cat, str(cat))
                print(f'  {nm}  ->  {m}')
except Exception as e:
    print('  读取失败:', e)

print()
print('=' * 60)
print('9. Guest 账户')
print('=' * 60)
print(run('net user guest'))

print()
print('=' * 60)
print('10. 关键服务启动类型')
print('=' * 60)
for svc, label in [
    ('LanmanServer', 'Server 服务(共享核心)'),
    ('LanmanWorkstation', 'Workstation(访问共享)'),
    ('fdPHost', 'Function Discovery Provider Host'),
    ('FDResPub', 'Function Discovery Resource Publication'),
    ('SSDPSRV', 'SSDP Discovery'),
    ('upnphost', 'UPnP Device Host'),
    ('lmhosts', 'TCP/IP NetBIOS Helper'),
]:
    v = rd(HKLM, rf'SYSTEM\CurrentControlSet\Services\{svc}', 'Start')
    m = {0: '0-引导', 1: '1-系统', 2: '2-自动', 3: '3-手动', 4: '4-已禁用'}.get(v, v)
    print(f'  {svc:<22} {label:<32} Start={m}')
