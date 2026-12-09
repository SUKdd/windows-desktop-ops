# -*- coding: utf-8 -*-
"""细看 AIDA64 两个出口的完整内容。"""
import ctypes, os, re, sys
from ctypes import wintypes

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
k32.OpenFileMappingW.restype = wintypes.HANDLE
k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                              wintypes.DWORD, ctypes.c_size_t]
k32.MapViewOfFile.restype = wintypes.LPVOID
k32.UnmapViewOfFile.argtypes = [wintypes.LPCVOID]
k32.CloseHandle.argtypes = [wintypes.HANDLE]
k32.VirtualQuery.argtypes = [wintypes.LPCVOID, ctypes.c_void_p, ctypes.c_size_t]
k32.VirtualQuery.restype = ctypes.c_size_t

FILE_MAP_READ = 0x0004


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ('BaseAddress', ctypes.c_void_p),
        ('AllocationBase', ctypes.c_void_p),
        ('AllocationProtect', wintypes.DWORD),
        ('RegionSize', ctypes.c_size_t),
        ('State', wintypes.DWORD),
        ('Protect', wintypes.DWORD),
        ('Type', wintypes.DWORD),
    ]

print('=== 共享内存 AIDA64_SensorValues ===')
h = k32.OpenFileMappingW(FILE_MAP_READ, False, 'AIDA64_SensorValues')
print('handle =', h)
if h:
    p = k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
    print('ptr =', p)
    if p:
        mbi = MEMORY_BASIC_INFORMATION()
        got = k32.VirtualQuery(p, ctypes.byref(mbi), ctypes.sizeof(mbi))
        print('VirtualQuery =', got, ' RegionSize =', mbi.RegionSize)
        size = mbi.RegionSize if got else 8192
        buf = ctypes.string_at(p, size)
        end = buf.find(b'\x00\x00')
        if end < 0:
            end = buf.find(b'\x00')
        nz = buf[:end] if end > 0 else buf.rstrip(b'\x00')
        print('映射大小 =', size, ' 有效长度 =', len(nz), '字节')
        txt = nz.decode('gbk', 'replace')
        ids = re.findall(r'<id>([^<]+)</id>', txt)
        print('条目数 =', len(ids))
        print('完整 ID 列表:')
        for i in range(0, len(ids), 8):
            print('   ' + ', '.join(ids[i:i + 8]))
        with open('_smem_dump.txt', 'w', encoding='utf-8') as f:
            f.write(txt)
        print('原始文本 -> _smem_dump.txt')
        k32.UnmapViewOfFile(p)
    k32.CloseHandle(h)

print()
print('=== 注册表 SensorValues ===')
import winreg
k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\FinalWire\AIDA64\SensorValues')
n_sub, n_val, _ = winreg.QueryInfoKey(k)
print('子键 =', n_sub, ' 值 =', n_val)
names = []
for i in range(n_val):
    try:
        n, v, t = winreg.EnumValue(k, i)
        names.append((n, v, t))
    except OSError:
        pass
winreg.CloseKey(k)
print('前 60 个值的名字:')
for n, v, t in names[:60]:
    print('   %-28s = %-30s (type %d)' % (n, str(v)[:30], t))
print('...')
print('最后 20 个:')
for n, v, t in names[-20:]:
    print('   %-28s = %-30s' % (n, str(v)[:30]))
pref = {}
for n, _, _ in names:
    pfx = n.split('.')[0] if '.' in n else n
    pref[pfx] = pref.get(pfx, 0) + 1
print('前缀统计:', pref)
