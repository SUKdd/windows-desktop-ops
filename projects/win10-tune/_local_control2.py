# -*- coding: utf-8 -*-
"""对照组 2：把老机器上几个"可疑的显式值"拿到本地健康机器上比对。

关键要判定：
  SessionPoolSize / SessionViewSize 是不是被"优化工具"写死的？
  （这两个值控制会话空间内存，而卡顿正好发生在"创建会话 1"那一刻）
"""
import os
import winreg

SM = r'SYSTEM\CurrentControlSet\Control\Session Manager'
MM = SM + r'\Memory Management'


def vals(path, only=None):
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path)
    except OSError as e:
        print('   (打不开: %s)' % e)
        return
    n_sub, n_val, _ = winreg.QueryInfoKey(k)
    got = {}
    for i in range(n_val):
        name, data, typ = winreg.EnumValue(k, i)
        got[name] = data
    for name in (only or sorted(got)):
        if name in got:
            d = got[name]
            if isinstance(d, bytes):
                d = '<%d 字节二进制>' % len(d)
            print('   %-38s = %r' % (name, d))
        elif only:
            print('   %-38s = (不存在)' % name)
    winreg.CloseKey(k)


print('=' * 74)
print('  [1] Session Manager\\Memory Management  —— 重点看这两个值在不在')
print('=' * 74)
vals(MM, only=['SessionPoolSize', 'SessionViewSize', 'PagedPoolSize',
               'NonPagedPoolSize', 'PagingFiles', 'SystemPages',
               'ClearPageFileAtShutdown', 'LargeSystemCache',
               'DisablePagingExecutive', 'PhysicalAddressExtension'])

print()
print('=' * 74)
print('  [2] Session Manager 本键（对比 BootExecute / 超时 / 会话数）')
print('=' * 74)
vals(SM, only=['BootExecute', 'AutoChkTimeout', 'CriticalSectionTimeout',
               'ResourceTimeoutCount', 'NumberOfInitialSessions',
               'ProcessorControl', 'ProtectionMode', 'BootShell',
               'ObjectDirectories', 'GlobalFlag'])

print()
print('=' * 74)
print('  [3] SubSystems —— 对比 csrss 启动行（SharedSection 是关键）')
print('=' * 74)
vals(SM + r'\SubSystems')

print()
print('=' * 74)
print('  [4] GraphicsDrivers\\ScaleFactors 规模')
print('=' * 74)
try:
    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                       r'SYSTEM\CurrentControlSet\Control\GraphicsDrivers\ScaleFactors')
    n_sub, n_val, _ = winreg.QueryInfoKey(k)
    print('   子键 %d 个, 值 %d 个' % (n_sub, n_val))
    winreg.CloseKey(k)
except OSError as e:
    print('   ', e)

print()
print('=' * 74)
print('  [5] 配置单元文件大小（和老机器比）')
print('=' * 74)
for f in [r'C:\Windows\System32\config\SYSTEM',
          r'C:\Windows\System32\config\SOFTWARE',
          r'C:\Windows\System32\config\COMPONENTS',
          r'C:\Windows\System32\config\DRIVERS']:
    if os.path.exists(f):
        print('   %-56s %9.2f MB' % (f, os.path.getsize(f) / 1024.0 / 1024.0))
    else:
        print('   %-56s (不存在)' % f)

print()
print('=' * 74)
print('  [6] 驱动垫片对照（确认 Srbshim 是通用的）')
print('=' * 74)
try:
    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                       r'SYSTEM\CurrentControlSet\Control\Compatibility\Driver')
    n_sub, _, _ = winreg.QueryInfoKey(k)
    print('   Compatibility\\Driver 子键 %d 个' % n_sub)
    winreg.CloseKey(k)
except OSError as e:
    print('   ', e)

print()
print('=' * 74)
print('  [7] Driver Verifier 对照')
print('=' * 74)
vals(MM, only=['VerifyDriverLevel', 'VerifyDrivers'])
