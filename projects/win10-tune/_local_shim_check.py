# -*- coding: utf-8 -*-
"""对照组：在本地这台机器上查同一个注册表位置，看 storahci.sys 的垫片是不是"人人都有"。

纯 winreg，不调任何外部命令（Bash 里 powershell/reg 都被安全策略拦）。
"""
import winreg

PATHS = [
    (winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Compatibility\Driver'),
    (winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Compatibility'),
    (winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\AppCompatFlags'),
]


def dump_values(hive, path, indent='      '):
    try:
        k = winreg.OpenKey(hive, path)
    except OSError as e:
        print('%s(打不开: %s)' % (indent, e))
        return
    n_sub, n_val, _ = winreg.QueryInfoKey(k)
    for i in range(n_val):
        name, data, typ = winreg.EnumValue(k, i)
        if isinstance(data, (list, tuple)):
            print('%s%s = [' % (indent, name))
            for item in data:
                print('%s    %r' % (indent, item))
            print('%s]' % indent)
        else:
            print('%s%s = %r  (type=%d)' % (indent, name, data, typ))
    winreg.CloseKey(k)


def walk(hive, path, depth=0, maxdepth=3):
    ind = '    ' * (depth + 1)
    try:
        k = winreg.OpenKey(hive, path)
    except OSError:
        return
    n_sub, n_val, _ = winreg.QueryInfoKey(k)
    print('%s[%s]  (%d 个子键, %d 个值)' % (ind, path, n_sub, n_val))
    dump_values(hive, path, ind + '  ')
    if depth < maxdepth:
        for i in range(n_sub):
            try:
                sub = winreg.EnumKey(k, i)
            except OSError:
                break
            walk(hive, path + '\\' + sub, depth + 1, maxdepth)
    winreg.CloseKey(k)


print('=' * 74)
print('  本地机器对照：驱动垫片注册表')
print('=' * 74)
for hive, p in PATHS:
    print()
    print('--- %s ---' % p)
    walk(hive, p)

print()
print('=' * 74)
print('  顺带看本地是否也存在 storahci.sys 服务项')
print('=' * 74)
for p in [r'SYSTEM\CurrentControlSet\Services\storahci']:
    print('--- %s ---' % p)
    dump_values(winreg.HKEY_LOCAL_MACHINE, p, '  ')

print()
print('本地 Windows 版本:')
try:
    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Windows NT\CurrentVersion')
    for n in ('ProductName', 'DisplayVersion', 'CurrentBuild', 'UBR'):
        try:
            v, _ = winreg.QueryValueEx(k, n)
            print('  %s = %s' % (n, v))
        except OSError:
            pass
    winreg.CloseKey(k)
except OSError as e:
    print('  ', e)
