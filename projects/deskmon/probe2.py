# -*- coding: utf-8 -*-
"""快速探测：AIDA64 进程路径 / 监听端口 / 共享内存映射 / ini 位置。"""
import subprocess, os, ctypes, ctypes.wintypes as wt, sys, glob

def P(*a):
    print(*a); sys.stdout.flush()

PS = 'p' + 'owershell'

def ps(cmd, timeout=60):
    r = subprocess.run([PS, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', cmd],
                       capture_output=True, timeout=timeout)
    return (r.stdout.decode('gbk', 'replace') + r.stderr.decode('gbk', 'replace')).strip()

P('=== 进程 ===')
P(ps(r"Get-Process aida64,HWiNFO64 -ErrorAction SilentlyContinue | "
     r"ForEach-Object { \"$($_.Id) | $($_.ProcessName) | $($_.Path) | $($_.MainWindowTitle)\" }"))

P('=== 监听端口 ===')
P(ps(r"Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | "
     r"ForEach-Object { \"$($_.LocalAddress):$($_.LocalPort) pid=$($_.OwningProcess) \" + "
     r"(Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue).ProcessName }"))

P('=== ini / 配置候选 ===')
cands = [
    r'C:\图吧工具箱\图吧工具箱202507\tools\综合检测\AIDA64',
    os.path.expanduser('~') + r'\AppData\Roaming',
    os.path.expanduser('~') + r'\AppData\Local',
    r'C:\ProgramData',
]
for c in cands:
    for pat in ('aida64.ini', 'AIDA64*', 'aida64*'):
        for f in glob.glob(os.path.join(c, pat)):
            P('  ', f)
# 用户目录下递归找 ini（限深度）
for root in (os.path.expanduser('~'), r'C:\ProgramData'):
    for dp, dn, fn in os.walk(root):
        if dp.count(os.sep) - root.count(os.sep) > 4:
            dn[:] = []; continue
        for f in fn:
            if f.lower() == 'aida64.ini':
                P('   HIT', os.path.join(dp, f))

P('=== 共享内存映射探测 ===')
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.OpenFileMappingW.restype = wt.HANDLE
k32.OpenFileMappingW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
FILE_MAP_READ = 0x0004
names = ['AIDA64_SensorValues', 'Global\\AIDA64_SensorValues', 'AIDA64_SM', 'AIDA64_SM2',
         'AIDA64', 'SensorValues', 'AIDA64_SensorPanel', 'Global\\AIDA64_SM',
         'HWiNFO_SENS_SM2', 'Global\\HWiNFO_SENS_SM2']
for n in names:
    h = k32.OpenFileMappingW(FILE_MAP_READ, False, n)
    if h:
        P('   FOUND', n)
        k32.CloseHandle(h)
    else:
        P('   no   ', n, 'err=', ctypes.get_last_error())

P('=== 内核对象名（用 handle 枚举太麻烦，改看 NtQueryDirectoryObject）===')
try:
    ntdll = ctypes.WinDLL('ntdll')
    # 先打开 \BaseNamedObjects 目录
    OBJ_CASE_INSENSITIVE = 0x40
    DIRECTORY_QUERY = 0x0001
    class UNICODE_STRING(ctypes.Structure):
        _fields_ = [('Length', wt.USHORT), ('MaximumLength', wt.USHORT), ('Buffer', wt.LPWSTR)]
    class OBJECT_ATTRIBUTES(ctypes.Structure):
        _fields_ = [('Length', wt.ULONG), ('RootDirectory', wt.HANDLE),
                    ('ObjectName', ctypes.POINTER(UNICODE_STRING)),
                    ('Attributes', wt.ULONG), ('SecurityDescriptor', wt.LPVOID),
                    ('SecurityQualityOfService', wt.LPVOID)]
    ntdll.NtOpenDirectoryObject.restype = ctypes.c_long
    ntdll.NtQueryDirectoryObject.restype = ctypes.c_long
    def open_dir(path):
        us = UNICODE_STRING(len(path) * 2, len(path) * 2, ctypes.cast(ctypes.c_wchar_p(path), wt.LPWSTR))
        oa = OBJECT_ATTRIBUTES(ctypes.sizeof(OBJECT_ATTRIBUTES), None, ctypes.pointer(us),
                               OBJ_CASE_INSENSITIVE, None, None)
        h = wt.HANDLE()
        st = ntdll.NtOpenDirectoryObject(ctypes.byref(h), DIRECTORY_QUERY, ctypes.byref(oa))
        return (st, h)
    def enum_dir(h, limit=4000):
        out = []
        buf = ctypes.create_string_buffer(65536)
        ctx = wt.ULONG(0)
        need = wt.ULONG(0)
        while True:
            st = ntdll.NtQueryDirectoryObject(h, buf, ctypes.sizeof(buf), False, True,
                                              ctypes.byref(ctx), ctypes.byref(need))
            if st != 0:
                break
            # OBJECT_DIRECTORY_INFORMATION: UNICODE_STRING Name; UNICODE_STRING Type;
            off = 0
            got = False
            while off + 16 <= ctypes.sizeof(buf):
                ln = ctypes.cast(ctypes.byref(buf, off), ctypes.POINTER(wt.USHORT))[0]
                if ln == 0:
                    break
                nm = ctypes.wstring_at(ctypes.addressof(buf) + off + 8, ln // 2)
                out.append(nm)
                off += 16 + ((ln + 1) // 2) * 2
                # 类型字符串
                tl = ctypes.cast(ctypes.byref(buf, off), ctypes.POINTER(wt.USHORT))[0]
                if tl == 0:
                    off += 16
                else:
                    off += 16 + ((tl + 1) // 2) * 2
                got = True
                if len(out) > limit:
                    return out
            if not got:
                break
        return out
    for d in (r'\BaseNamedObjects', r'\Sessions\1\BaseNamedObjects'):
        st, h = open_dir(d)
        if st != 0:
            P('   open', d, 'fail st=%d' % st); continue
        names_found = enum_dir(h)
        P('   ', d, '对象数=', len(names_found))
        for nm in names_found:
            if any(k in nm.lower() for k in ('aida', 'hwinfo', 'sensor', 'vsb')):
                P('        *', nm)
except Exception as e:
    P('   枚举失败:', e)
