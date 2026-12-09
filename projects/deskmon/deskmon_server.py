# -*- coding: utf-8 -*-
"""
台式机传感器看板（本地 HTTP 服务）

数据来源：AIDA64 的「桌面小工具」输出
    HKCU\\Software\\FinalWire\\AIDA64\\VistaSidebar\\List        = "ID1,ID2,..."
    HKCU\\...\\VistaSidebar\\Label.<ID>  = 中文名
    HKCU\\...\\VistaSidebar\\Value.<ID>  = 当前值
    HKCU\\...\\VistaSidebar\\Style.<ID>  = 该值的颜色样式

用法：
    python deskmon_server.py                 # 起服务（默认 0.0.0.0:8777）
    python deskmon_server.py --port 8777
    python deskmon_server.py --probe         # 只打印一次原始数据，不起服务
"""
import argparse, ctypes, html, json, os, re, sys, threading, time, traceback

try:
    import winreg
except ImportError:
    winreg = None

try:
    from ctypes import wintypes
except ImportError:
    wintypes = None

HINT = ('还没读到 AIDA64 的数据。请在 AIDA64 里操作：'
        '文件 → 设置 → 外部程序 → 勾选「允许共享内存」和「允许将监测数据写入注册表」，'
        '再点「全选(S)」→「确定」。')

# ------------------------------------------------- AIDA64 共享内存（首选通道）
# 勾选「允许共享内存」后 AIDA64 会创建名为 AIDA64_SensorValues 的共享内存，
# 内容是 <id>…</id><label>…</label><value>…</value> 这样的 XML 片段。
SMEM_NAMES = ['AIDA64_SensorValues', r'Global\AIDA64_SensorValues']
FILE_MAP_READ = 0x0004


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [
        ('BaseAddress', ctypes.c_void_p),
        ('AllocationBase', ctypes.c_void_p),
        ('AllocationProtect', wintypes.DWORD) if wintypes else ('AllocationProtect', ctypes.c_ulong),
        ('RegionSize', ctypes.c_size_t),
        ('State', wintypes.DWORD) if wintypes else ('State', ctypes.c_ulong),
        ('Protect', wintypes.DWORD) if wintypes else ('Protect', ctypes.c_ulong),
        ('Type', wintypes.DWORD) if wintypes else ('Type', ctypes.c_ulong),
    ]


_k32 = None
if os.name == 'nt' and wintypes is not None:
    try:
        _k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        _k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
        _k32.OpenFileMappingW.restype = wintypes.HANDLE
        _k32.MapViewOfFile.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                                       wintypes.DWORD, ctypes.c_size_t]
        _k32.MapViewOfFile.restype = wintypes.LPVOID
        _k32.UnmapViewOfFile.argtypes = [wintypes.LPCVOID]
        _k32.CloseHandle.argtypes = [wintypes.HANDLE]
        _k32.VirtualQuery.argtypes = [wintypes.LPCVOID, ctypes.c_void_p, ctypes.c_size_t]
        _k32.VirtualQuery.restype = ctypes.c_size_t
    except Exception:
        _k32 = None


def _mapped_size(p):
    """问出映射区真实长度，避免读越界触发 access violation。"""
    try:
        mbi = MEMORY_BASIC_INFORMATION()
        if _k32.VirtualQuery(p, ctypes.byref(mbi), ctypes.sizeof(mbi)):
            if 0 < mbi.RegionSize <= (16 << 20):
                return int(mbi.RegionSize)
    except Exception:
        pass
    return 16384


def _decode_blob(buf):
    """共享内存的字节块可能是 UTF-16LE / UTF-8 / GBK，逐个试。"""
    if len(buf) > 8 and buf[1] == 0 and buf[3] == 0:
        cands = ['utf-16-le', 'utf-8', 'gbk']
    else:
        cands = ['utf-8', 'gbk', 'utf-16-le']
    for enc in cands:
        try:
            t = buf.decode(enc)
        except Exception:
            continue
        t = t.split('\x00')[0]
        if '<id>' in t:
            return t
    return None


def parse_smem(txt):
    items = []
    for chunk in txt.split('<id>')[1:]:
        m = re.match(r'([^<]*)</id>', chunk)
        if not m:
            continue
        i = m.group(1).strip()
        if not i:
            continue
        ml = re.search(r'<label>([^<]*)</label>', chunk)
        mv = re.search(r'<value>([^<]*)</value>', chunk)
        if mv is None:
            continue
        lab = cn_label(i, (ml.group(1).strip() if ml else '') or i)
        val = mv.group(1).strip()
        num, unit = split_num(val)
        unit = unit_of(i, unit, num)
        items.append({
            'id': i, 'label': lab, 'value': val, 'num': num, 'unit': unit,
            'style': '', 'group': group_of(i), 'kind': kind_of(i, unit),
        })
    return items


def read_smem():
    """返回 (items, note)。注意必须用 OpenFileMappingW —— mmap(tagname=…)
    在映射不存在时会自己造一个，读出来永远是空。"""
    if _k32 is None:
        return None, '非 Windows 环境'
    for name in SMEM_NAMES:
        h = _k32.OpenFileMappingW(FILE_MAP_READ, False, name)
        if not h:
            continue
        p = None
        try:
            p = _k32.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
            if not p:
                continue
            size = _mapped_size(p)
            buf = ctypes.string_at(p, size)
            txt = _decode_blob(buf)
            if not txt:
                return None, '共享内存存在但内容为空'
            return parse_smem(txt), None
        except Exception as e:
            return None, '共享内存读取异常: %s' % e
        finally:
            try:
                if p:
                    _k32.UnmapViewOfFile(p)
            except Exception:
                pass
            try:
                _k32.CloseHandle(h)
            except Exception:
                pass
    return None, '共享内存 AIDA64_SensorValues 不存在'


# ---------------------------------------------------------------- 注册表通道
REG_CANDIDATES = [
    (winreg.HKEY_CURRENT_USER, r'Software\FinalWire\AIDA64\VistaSidebar') if winreg else None,
    (winreg.HKEY_LOCAL_MACHINE, r'Software\FinalWire\AIDA64\VistaSidebar') if winreg else None,
    (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Wow6432Node\FinalWire\AIDA64\VistaSidebar') if winreg else None,
    (winreg.HKEY_CURRENT_USER, r'Software\FinalWire\AIDA64\SensorValues') if winreg else None,
    (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Wow6432Node\FinalWire\AIDA64\SensorValues') if winreg else None,
]
REG_CANDIDATES = [c for c in REG_CANDIDATES if c]


def _read_values(root, path):
    out = {}
    try:
        k = winreg.OpenKey(root, path)
    except OSError:
        return None
    try:
        n_sub, n_val, _ = winreg.QueryInfoKey(k)
        for i in range(n_val):
            try:
                name, data, _t = winreg.EnumValue(k, i)
                out[name] = data
            except OSError:
                pass
    finally:
        winreg.CloseKey(k)
    return out


def _read_reg(root, path):
    """从某个注册表键里解析出传感器条目。"""
    vals = _read_values(root, path)
    if not vals:
        return None
    ids = []
    lst = str(vals.get('List', '') or '')
    ids = [x.strip() for x in lst.split(',') if x.strip()]
    if not ids:
        # 有些版本不用 List，直接就是 Value.<ID>
        ids = sorted({n.split('.', 1)[1] for n in vals
                      if n.startswith('Value.') and '.' in n})
    if not ids:
        return None
    items = []
    for i in ids:
        value = vals.get('Value.' + i)
        if value is None:
            continue
        label = vals.get('Label.' + i)
        style = vals.get('Style.' + i, '') or ''
        lab = cn_label(i, str(label) if label else i)
        val = str(value)
        num, unit = split_num(val)
        unit = unit_of(i, unit, num)
        items.append({
            'id': i, 'label': lab, 'value': val, 'num': num, 'unit': unit,
            'style': str(style), 'group': group_of(i), 'kind': kind_of(i, unit),
        })
    return items or None


def _find_reg_anywhere():
    """兜底：在 AIDA64 的注册表树下动态找一个像传感器数据的子键。"""
    if not winreg:
        return None, ''
    base = r'Software\FinalWire\AIDA64'
    for root, base_path in ((winreg.HKEY_CURRENT_USER, base),
                            (winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE\\Wow6432Node\\' + base)):
        try:
            k = winreg.OpenKey(root, base_path)
        except OSError:
            continue
        try:
            n_sub, _, _ = winreg.QueryInfoKey(k)
            names = []
            for i in range(n_sub):
                try:
                    names.append(winreg.EnumKey(k, i))
                except OSError:
                    pass
        finally:
            winreg.CloseKey(k)
        for n in names:
            sub = base_path + '\\' + n
            items = _read_reg(root, sub)
            if items:
                return items, sub
    return None, ''


def read_aida():
    """返回 (items, err, src)。items = [{'id','label','value','num','unit',…}]"""
    items, note = read_smem()
    if items:
        return items, None, 'AIDA64 共享内存'

    for root, path in REG_CANDIDATES:
        items = _read_reg(root, path)
        if items:
            return items, None, 'AIDA64 注册表 \\' + path

    items, sub = _find_reg_anywhere()
    if items:
        return items, None, 'AIDA64 注册表 \\' + sub

    err = HINT
    if note and '不存在' not in note:
        err = note + '；' + HINT
    return None, err, ''


def split_num(v):
    """把 "5287" / "86.97" 拆成 (数字, 单位)。
    单位部分不允许再含数字，这样 "10:07:37"、"3840 x 2160"、"DDR4-2667"
    这类值会整体当成字符串，不会被误拆。"""
    s = (v or '').strip()
    m = re.match(r'^(-?[\d.]+)\s*([^\d]*)$', s)
    if m and m.group(1):
        try:
            return float(m.group(1)), m.group(2).strip()
        except ValueError:
            pass
    return None, s


GROUP_ORDER = ['负载', '频率', '内存', '显卡', '温度', '风扇', '电压', '电流', '功耗',
               '存储', '网络', '系统', '时间', '其他']

# 日期/时间这一类对看传感器没意义，前端默认折叠
NOISE_GROUPS = {'时间'}

TIME_IDS = {
    'SDATE', 'SYEAR', 'SMONTH', 'SMONTHNAME', 'SDAYOFMONTH', 'SDOW', 'SDOWNAME',
    'SWEEKOFYEAR', 'STIME', 'STIMENS', 'SHOUR12', 'SHOUR24', 'SMIN', 'SSEC',
    'SUPTIME', 'SUPTIMENS',
}
MEM_IDS = {'SUSEDMEM', 'SFREEMEM', 'SVMEMUSAGE', 'SUSEDVMEM', 'SFREEVMEM'}
NET_IDS = {'SPRIIPADDR', 'SEXTIPADDR'}
DISK_IDS = {'SDESKRES', 'SMASTVOL', 'SSLISTA'}


def group_of(i):
    if i in TIME_IDS:
        return '时间'
    if i.startswith('SNIC') or i in NET_IDS:
        return '网络'
    if i.startswith('SDSK') or i in DISK_IDS:
        return '存储'
    if i.startswith('T'):
        return '温度'
    if i.startswith('F') or i.startswith('D'):
        return '风扇'
    if i.startswith('V'):
        return '电压'
    if i.startswith('C'):
        return '电流'
    if i.startswith('P'):
        return '功耗'
    if i.startswith('SGPU'):
        return '显卡'
    if i.endswith('UTI') or i in ('SPROCESSES', 'SUSERS'):
        return '负载'
    if i in MEM_IDS:
        return '内存'
    if 'CLK' in i or 'FSB' in i or 'MUL' in i or i in ('SMEMSPEED', 'SMEMTIM', 'SDRAMFSB'):
        return '频率'
    if i.startswith('S'):
        return '系统'
    return '其他'


CN = {
    'SCPUCLK': 'CPU 频率', 'SCPUMUL': 'CPU 倍频', 'SCPUFSB': 'CPU 外频',
    'SCPUUTI': 'CPU 占用率', 'SMEMUTI': '内存占用率', 'SVIRTMEMUTI': '虚拟内存占用',
    'SNBMUL': '北桥倍频', 'SNBCLK': '北桥频率', 'SMEMCLK': '内存频率',
    'SMEMSPEED': '内存规格', 'SDRAMFSB': '内存外频', 'SMEMTIM': '内存时序',
    'SUSEDMEM': '已用内存', 'SFREEMEM': '可用内存', 'SVMEMUSAGE': '显存占用',
    'SUSEDVMEM': '已用虚拟内存', 'SFREEVMEM': '可用虚拟内存',
    'SPROCESSES': '进程数', 'SUSERS': '登录用户',
    'SMOBONAME': '主板型号', 'SBIOSVER': 'BIOS 版本', 'SDESKRES': '分辨率',
    'SVREFRATE': '刷新率', 'SMASTVOL': '主音量', 'SBATT': '电池', 'SRTSSFPS': '帧率',
    'SSLISTA': 'SMART 状态',
    'TMOBO': '主板温度', 'TCPU': 'CPU 温度', 'TCPUSOCK': 'CPU 插槽温度',
    'TCPUPKG': 'CPU 封装温度', 'TCPUIAC': 'CPU IA 核心温度', 'TPCHDIO': 'PCH 温度',
    'TGPU1': 'GPU 温度', 'TGPU1MEM': '显存温度',
    'FCPU': 'CPU 风扇', 'FGPU1': 'GPU 风扇', 'FGPU1GPU2': 'GPU 风扇 2',
    'DGPU1': 'GPU 风扇占空比', 'DGPU1GPU2': 'GPU 风扇 2 占空比',
    'VCPU': 'CPU 核心电压', 'VCPUAUX': 'CPU 辅助电压', 'VCPUVID': 'CPU VID',
    'VCPUVDDA': 'CPU VDDA', 'VCPUVDDQ': 'CPU VDDQ',
    'V3VSB': '3VSB', 'VPCH105V': 'PCH 1.05V',
    'VGPU1': 'GPU 电压', 'VGPU1MEM': '显存电压', 'VGPU1PCIE': 'GPU PCIe 电压',
    'VGPU112VHPWR': 'GPU 12VHPWR',
    'CGPU1PCIE': 'GPU PCIe 电流', 'CGPU112VHPWR': 'GPU 12VHPWR 电流',
    'PCPUPKG': 'CPU 功耗', 'PCPUIAC': 'CPU IA 核心功耗', 'PCPUGTC': 'CPU 核显功耗',
    'PGPU1': 'GPU 功耗', 'PGPU1TDPP': 'GPU 功耗占比', 'PGPU1PCIE': 'GPU PCIe 功耗',
    'PGPU112VHPWR': 'GPU 12VHPWR 功耗',
    'SGPU1CLK': 'GPU 频率', 'SGPU1MEMCLK': '显存频率', 'SGPU1UTI': 'GPU 占用率',
    'SGPU1MCUTI': '显存控制器占用', 'SGPU1VEUTI': '视频引擎占用',
    'SGPU1BIUTI': 'GPU 总线占用', 'SGPU1USEDDEMEM': 'GPU 专用显存',
    'SGPU1USEDDYMEM': 'GPU 共享显存', 'SGPU1BUSTYP': 'GPU 总线类型',
    'SGPU1PERFCAP': 'GPU 算力',
    'SNIC1DLRATE': '下载速率', 'SNIC1ULRATE': '上传速率',
    'SNIC1TOTDL': '累计下载', 'SNIC1TOTUL': '累计上传', 'SNIC1CONNSPD': '连接速率',
    'SPRIIPADDR': '内网 IP', 'SEXTIPADDR': '公网 IP',
    'SUPTIME': '开机时长', 'SUPTIMENS': '开机时长',
    'SDATE': '日期', 'SYEAR': '年', 'SMONTH': '月', 'SMONTHNAME': '月份名',
    'SDAYOFMONTH': '日', 'SDOW': '星期', 'SDOWNAME': '星期名',
    'SWEEKOFYEAR': '年内周数', 'STIME': '时间', 'STIMENS': '时间',
    'SHOUR12': '小时 (12h)', 'SHOUR24': '小时 (24h)', 'SMIN': '分', 'SSEC': '秒',
    'SCC-1': 'CPU 核心', 'TCC-1': 'CPU 核心',
}

_RE_CORE_CLK = re.compile(r'^SCC-(\d+)-(\d+)$')
_RE_CORE_TMP = re.compile(r'^TCC-(\d+)-(\d+)$')


def cn_label(i, fallback):
    if i in CN:
        return CN[i]
    m = _RE_CORE_CLK.match(i)
    if m:
        return 'CPU 核心 #%s 频率' % m.group(2)
    m = _RE_CORE_TMP.match(i)
    if m:
        return 'CPU 核心 #%s 温度' % m.group(2)
    if i.startswith('THDD'):
        n = i[4:].split('TS')[0]
        return '硬盘 %s 温度' % n
    if i.startswith('SDSK'):
        m = re.match(r'^SDSK(\d+)(.*)$', i)
        if m:
            act = m.group(2)
            return {'ACT': '硬盘 %s 活动' % m.group(1),
                    'READSPD': '硬盘 %s 读取速率' % m.group(1),
                    'WRITESPD': '硬盘 %s 写入速率' % m.group(1)}.get(act, fallback)
    m = re.match(r'^SNIC(\d+)(DLRATE|ULRATE|TOTDL|TOTUL|CONNSPD)$', i)
    if m:
        return {'DLRATE': '网卡 %s 下载速率', 'ULRATE': '网卡 %s 上传速率',
                'TOTDL': '网卡 %s 累计下载', 'TOTUL': '网卡 %s 累计上传',
                'CONNSPD': '网卡 %s 连接速率'}[m.group(2)] % m.group(1)
    return fallback


MB_IDS = {'SUSEDMEM', 'SFREEMEM', 'SUSEDVIRTMEM', 'SFREEVIRTMEM',
          'SUSEDVMEM', 'SFREEVMEM', 'SGPU1USEDDEMEM', 'SGPU1USEDDYMEM'}


def unit_of(i, unit, num):
    """共享内存的 <value> 不带单位，按 ID 补上。
    非数值（"3840 x 2160"、"10:07:37"）一律不给单位。"""
    if num is None:
        return ''
    if unit:
        return unit
    if i in MB_IDS:
        return 'MB'
    if i == 'SVMEMUSAGE':
        return '%'
    if i == 'SVREFRATE':
        return 'Hz'
    if i.startswith('T'):
        return '°C'
    if i.startswith('D'):
        return '%'
    if i.startswith('F'):
        return 'RPM'
    if i.startswith('V'):
        return 'V'
    if i.startswith('C'):
        return 'A'
    if i.startswith('P'):
        return 'W'
    if i.endswith('UTI') or i == 'SBATT':
        return '%'
    if 'CLK' in i or 'FSB' in i:
        return 'MHz'
    if i.endswith('MUL'):
        return 'x'
    if i.endswith('TOTDL') or i.endswith('TOTUL'):
        return 'GB'
    if i.endswith('DLRATE') or i.endswith('ULRATE'):
        return 'KB/s'
    if i.endswith('CONNSPD'):
        return 'Mbps'
    if i == 'SRTSSFPS':
        return 'FPS'
    return ''


def kind_of(i, unit):
    u = (unit or '').strip()
    if '°C' in u or '℃' in u:
        return 'temp'
    if u == '%':
        return 'pct'
    if u.upper() == 'RPM':
        return 'fan'
    if u == 'V':
        return 'volt'
    if u == 'A':
        return 'curr'
    if u.upper() == 'W':
        return 'power'
    if u in ('MHz', 'x'):
        return 'freq'
    if u.endswith('B/s') or u in ('GB', 'MB', 'Mbps'):
        return 'net'
    if i.startswith('T'): return 'temp'
    if i.startswith('F'): return 'fan'
    if i.startswith('D'): return 'pct'
    if i.startswith('V'): return 'volt'
    if i.startswith('C'): return 'curr'
    if i.startswith('P'): return 'power'
    if i.endswith('UTI'): return 'pct'
    if 'CLK' in i or 'FSB' in i or i.endswith('MUL'): return 'freq'
    return 'other'


def color_for(it):
    """优先用 AIDA64 自己给的颜色，否则按阈值着色。"""
    st = it.get('style') or ''
    m = re.search(r'color\s*:\s*([#\w(),.%\s]+?)\s*(?:;|$)', st, re.I)
    if m:
        c = m.group(1).strip()
        if c and c.lower() not in ('inherit', 'initial'):
            return c
    n, k = it.get('num'), it.get('kind')
    if n is None:
        return '#e6e6e6'
    if k == 'temp':
        if n >= 85: return '#ff5c5c'
        if n >= 70: return '#ff9d3d'
        if n >= 55: return '#ffd83d'
        return '#6ee787'
    if k == 'pct':
        if n >= 90: return '#ff5c5c'
        if n >= 70: return '#ff9d3d'
        if n >= 40: return '#ffd83d'
        return '#6ee787'
    if k == 'fan': return '#7fd1ff'
    if k == 'volt': return '#c9a0ff'
    if k == 'curr': return '#ffd08a'
    if k == 'power': return '#ffb86b'
    if k == 'freq': return '#9fe1cb'
    if k == 'net': return '#85b7eb'
    return '#e6e6e6'


# ---------------------------------------------------------------- 采样线程
LOCK = threading.Lock()
STATE = {'ts': 0, 'items': None, 'err': '正在初始化…', 'src': ''}
SAMPLE_INTERVAL = 1.0


def sampler():
    while True:
        try:
            items, err, src = read_aida()
            with LOCK:
                STATE['ts'] = time.time()
                STATE['items'] = items
                STATE['err'] = err
                STATE['src'] = src or 'AIDA64'
        except Exception:
            with LOCK:
                STATE['ts'] = time.time()
                STATE['err'] = '读取异常: ' + traceback.format_exc(limit=1).splitlines()[-1]
        time.sleep(SAMPLE_INTERVAL)


def snapshot():
    with LOCK:
        age = time.time() - STATE['ts'] if STATE['ts'] else 999
        return {
            'host': HOSTNAME,
            'age': round(age, 1),
            'items': STATE['items'],
            'err': STATE['err'],
            'src': STATE['src'],
            'ts': STATE['ts'],
        }


HOSTNAME = os.environ.get('COMPUTERNAME') or 'DESKTOP'

# ---------------------------------------------------------------- HTTP 服务
PAGE = r"""<!doctype html>
<html lang="zh-CN"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>台式机传感器</title>
<style>
  :root{
    --bg:#04070a; --fg:#00ff41; --dim:#0d7a2c; --line:#0e3d1a;
    --panel:#07110a; --head:#0a1a0f; --warn:#ffb000; --bad:#ff3b30; --cyan:#22d3ee;
  }
  *{box-sizing:border-box}
  html,body{margin:0}
  body{background:var(--bg);color:var(--fg);
       font:13px/1.45 "Cascadia Mono","Consolas","DejaVu Sans Mono",monospace;
       -webkit-font-smoothing:antialiased}
  body::before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;
    background-image:linear-gradient(rgba(0,255,65,.045) 1px,transparent 1px),
                     linear-gradient(90deg,rgba(0,255,65,.045) 1px,transparent 1px);
    background-size:38px 38px}
  body::after{content:"";position:fixed;inset:0;z-index:99;pointer-events:none;
    background:repeating-linear-gradient(0deg,rgba(0,0,0,.20) 0 1px,transparent 1px 3px)}
  header{position:sticky;top:0;z-index:10;background:rgba(4,7,10,.95);
         border-bottom:1px solid var(--line);
         padding:9px 14px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
  .logo{font-weight:700;letter-spacing:2px;font-size:14px;
        text-shadow:0 0 9px rgba(0,255,65,.55)}
  .logo b{color:var(--cyan);font-weight:700}
  .meta{color:var(--dim);font-size:12px;letter-spacing:.5px}
  .live{display:inline-block;width:7px;height:7px;background:var(--fg);
        border-radius:50%;margin-right:6px;box-shadow:0 0 7px var(--fg);
        animation:pulse 1.4s infinite}
  .live.bad{background:var(--bad);box-shadow:0 0 7px var(--bad)}
  @keyframes pulse{0%,100%{opacity:1}50%{opacity:.2}}
  #clk{margin-left:auto;color:var(--dim)}
  main{position:relative;z-index:1;padding:12px;max-width:1500px;margin:0 auto;
       display:grid;gap:12px}
  .grid3{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));
         align-items:start}
  .panel{border:1px solid var(--line);background:var(--panel);border-radius:4px;overflow:hidden}
  .panel>h2{margin:0;padding:6px 10px;font-size:12px;font-weight:500;letter-spacing:1.5px;
            background:var(--head);border-bottom:1px solid var(--line);color:var(--fg);
            display:flex;justify-content:space-between}
  .panel>h2 em{color:var(--dim);font-style:normal}
  .rows{padding:8px 10px 10px}
  .row{display:grid;grid-template-columns:52px 1fr auto;align-items:baseline;
       gap:10px;padding:3px 0}
  .row .lbl{color:var(--dim);font-size:12px;letter-spacing:1px}
  .row .bar{color:var(--dim);font-size:12px;letter-spacing:-1px;white-space:nowrap;
            overflow:hidden}
  .row .val{font-size:19px;font-weight:700;text-align:right;white-space:nowrap;
            font-variant-numeric:tabular-nums;text-shadow:0 0 9px currentColor}
  .row .val.big{font-size:31px}
  .row .val u{font-size:11px;font-weight:400;text-decoration:none;
              color:var(--dim);margin-left:3px;text-shadow:none}
  .cols{padding:6px 10px 10px;columns:2;column-gap:22px}
  .cols.one{columns:1}
  @media(max-width:820px){.cols{columns:1}}
  .brow{break-inside:avoid;padding:2px 0}
  .bt{display:flex;justify-content:space-between;gap:10px;align-items:baseline;font-size:12px}
  .bt .n{color:#7fbf95;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .bt .v{font-variant-numeric:tabular-nums;white-space:nowrap;font-weight:700}
  .bb{color:var(--dim);font-size:11px;letter-spacing:-1px;line-height:1.05;overflow:hidden}
  canvas{display:block;width:100%;height:48px;margin-top:8px}
  .netrow{display:grid;grid-template-columns:26px 1fr auto;gap:8px;align-items:baseline;
          padding:3px 0}
  .netrow .ic{font-size:13px}
  .netrow .vl{font-size:20px;font-weight:700;text-align:right;white-space:nowrap;
              font-variant-numeric:tabular-nums;text-shadow:0 0 9px currentColor}
  .netrow .vl u{font-size:11px;font-weight:400;text-decoration:none;color:var(--dim);
                margin-left:3px;text-shadow:none}
  button{background:#0a1a0f;color:var(--fg);border:1px solid var(--line);
         border-radius:3px;padding:3px 10px;font:12px inherit;cursor:pointer;letter-spacing:1px}
  button:hover{background:#0e2614}
  .warn{margin:12px;padding:12px;border:1px solid #4a3a1a;background:#1a1405;
        border-radius:4px;color:var(--warn);line-height:1.7}
  footer{color:var(--dim);font-size:11px;text-align:center;padding:10px 0 22px;
         letter-spacing:1.5px}
  .hidden{display:none}
</style></head>
<body>
<header>
  <span class="logo">DESK<b>MON</b></span>
  <span class="meta"><span id="dot" class="live"></span><span id="stat">SYNC...</span></span>
  <span class="meta" id="src">-</span>
  <button id="tg" type="button">+ ALL DATA</button>
  <span class="meta" id="clk"></span>
</header>
<main>
  <div class="grid3" id="core"></div>
  <div class="panel" id="p-temp"></div>
  <div class="grid3">
    <div class="panel" id="p-pwr"></div>
    <div class="panel" id="p-fan"></div>
  </div>
  <div id="rest" class="hidden"></div>
</main>
<footer>DESKMON · AIDA64 SENSOR BRIDGE · 1 HZ · <span id="cnt">-</span></footer>
<script>
const ORDER = ['负载','频率','内存','显卡','温度','风扇','电压','电流','功耗','存储','网络','系统','时间','其他'];
const HIST = {dl:[], ul:[], n:90};
const PANELS = [
  {title:'CPU', rows:[
    ['TEMP', ['TCPUPKG','TCPU'], 1],
    ['PWR',  ['PCPUPKG'], 0],
    ['LOAD', ['SCPUUTI'], 0],
    ['CLK',  ['SCPUCLK'], 0],
    ['FAN',  ['FCPU'],    0]
  ]},
  {title:'GPU', rows:[
    ['TEMP', ['TGPU1'], 1],
    ['PWR',  ['PGPU1'], 0],
    ['LOAD', ['SGPU1UTI'], 0],
    ['CLK',  ['SGPU1CLK'], 0],
    ['FAN',  ['DGPU1','FGPU1'], 0]
  ]}
];
function esc(s){return String(s).replace(/[&<>"]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));}
function colorOf(it){
  const n = it.num, k = it.kind;
  if(n === null || n === undefined) return '#0d7a2c';
  if(k === 'temp') return n>=85?'#ff3b30':n>=70?'#ffb000':n>=55?'#e8ff3d':'#00ff41';
  if(k === 'pct')  return n>=90?'#ff3b30':n>=70?'#ffb000':n>=40?'#e8ff3d':'#00ff41';
  if(k === 'power')return n>=250?'#ff3b30':n>=150?'#ffb000':'#ff8c42';
  if(k === 'fan')  return '#22d3ee';
  if(k === 'volt') return '#a78bfa';
  if(k === 'curr') return '#ffd08a';
  if(k === 'freq') return '#7fdb9a';
  if(k === 'net')  return '#22d3ee';
  return '#00ff41';
}
function numOf(it){
  if(it.num === null || it.num === undefined) return esc(it.value);
  return String(Number.isInteger(it.num) ? it.num : it.num.toFixed(it.num < 100 ? 1 : 0));
}
function valHtml(it){ return numOf(it) + (it.unit ? '<u>' + esc(it.unit) + '</u>' : ''); }
function pctOf(it){
  const n = it.num;
  if(n === null || n === undefined) return null;
  if(it.kind === 'temp' || it.kind === 'pct') return n;
  if(it.kind === 'fan') return n / 2500 * 100;
  if(it.kind === 'freq') return n / 6000 * 100;
  if(it.kind === 'power') return n / 300 * 100;
  if(it.kind === 'volt') return n / 1.5 * 100;
  return null;
}
function bar(p, w){
  p = Math.max(0, Math.min(100, p || 0));
  const n = Math.round(p / 100 * w);
  return '█'.repeat(n) + '░'.repeat(w - n);
}
function pick(byId, ids){
  for(const id of ids){ const c = byId[id]; if(c && c.num !== 0) return c; }
  for(const id of ids){ if(byId[id]) return byId[id]; }
  return null;
}
function corePanel(spec, byId){
  let h = '<h2>' + spec.title + '<em>' + spec.title + '</em></h2><div class="rows">';
  for(const r of spec.rows){
    const it = pick(byId, r[1]);
    if(!it) continue;
    const p = pctOf(it);
    h += '<div class="row"><span class="lbl">' + r[0] + '</span>'
       + '<span class="bar">' + (p === null ? '' : bar(p, 18)) + '</span>'
       + '<span class="val' + (r[2] ? ' big' : '') + '" style="color:' + colorOf(it) + '">'
       + valHtml(it) + '</span></div>';
  }
  return h + '</div>';
}
function netPanel(byId){
  let best = 1, bestRate = -1, bestTot = -1;
  for(let n = 1; n <= 8; n++){
    const dl = byId['SNIC' + n + 'DLRATE'], ul = byId['SNIC' + n + 'ULRATE'];
    if(!dl && !ul) continue;
    const rate = ((dl && dl.num) || 0) + ((ul && ul.num) || 0);
    const td = byId['SNIC' + n + 'TOTDL'], tu = byId['SNIC' + n + 'TOTUL'];
    const tot = ((td && td.num) || 0) + ((tu && tu.num) || 0);
    if(rate > bestRate || (rate === bestRate && tot > bestTot)){
      bestRate = rate; bestTot = tot; best = n;
    }
  }
  const dl = byId['SNIC' + best + 'DLRATE'], ul = byId['SNIC' + best + 'ULRATE'];
  const td = byId['SNIC' + best + 'TOTDL'], tu = byId['SNIC' + best + 'TOTUL'];
  const sp = byId['SNIC' + best + 'CONNSPD'];
  HIST.dl.push((dl && dl.num) || 0);
  HIST.ul.push((ul && ul.num) || 0);
  if(HIST.dl.length > HIST.n){ HIST.dl.shift(); HIST.ul.shift(); }
  let peak = 100;
  for(const v of HIST.dl) if(v > peak) peak = v;
  for(const v of HIST.ul) if(v > peak) peak = v;
  peak = peak * 1.25;

  let h = '<h2>NET<em>NIC ' + best + (sp && sp.num ? ' · ' + sp.num + ' Mbps' : '') + '</em></h2><div class="rows">';
  h += '<div class="netrow"><span class="lbl">DL</span>'
     + '<span class="bar">' + bar((dl ? dl.num : 0) / peak * 100, 18) + '</span>'
     + '<span class="vl" style="color:#00ff41">' + (dl ? valHtml(dl) : '--') + '</span></div>';
  h += '<div class="netrow"><span class="lbl">UL</span>'
     + '<span class="bar">' + bar((ul ? ul.num : 0) / peak * 100, 18) + '</span>'
     + '<span class="vl" style="color:#22d3ee">' + (ul ? valHtml(ul) : '--') + '</span></div>';
  h += '<div class="netrow"><span class="lbl">TOT</span><span class="bar"></span>'
     + '<span class="vl" style="color:#0d7a2c;font-size:13px">'
     + (td ? numOf(td) : '0') + ' ↓ / ' + (tu ? numOf(tu) : '0') + ' ↑</span></div>';
  h += '<canvas id="spark"></canvas>';
  return h + '</div>';
}
function listPanel(el, title, arr, one){
  const box = document.getElementById(el);
  if(!arr.length){ box.innerHTML = ''; return; }
  let h = '<h2>' + title + '<em>' + arr.length + '</em></h2><div class="cols' + (one ? ' one' : '') + '">';
  for(const it of arr){
    const p = pctOf(it);
    h += '<div class="brow"><div class="bt"><span class="n">' + esc(it.label) + '</span>'
       + '<span class="v" style="color:' + colorOf(it) + '">' + valHtml(it) + '</span></div>'
       + '<div class="bb">' + (p === null ? '' : bar(p, 34)) + '</div></div>';
  }
  box.innerHTML = h + '</div>';
}
function drawSpark(){
  const c = document.getElementById('spark');
  if(!c) return;
  const w = c.clientWidth || 280, h = 48, dpr = window.devicePixelRatio || 1;
  c.width = Math.round(w * dpr); c.height = Math.round(h * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, w, h);
  let max = 1;
  for(const v of HIST.dl) if(v > max) max = v;
  for(const v of HIST.ul) if(v > max) max = v;
  max = max * 1.15;
  g.strokeStyle = 'rgba(0,255,65,.14)'; g.lineWidth = 1;
  for(let i = 1; i < 4; i++){
    const y = Math.round(h * i / 4) + 0.5;
    g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke();
  }
  function line(arr, color){
    if(arr.length < 2) return;
    const step = w / (HIST.n - 1), off = (HIST.n - arr.length) * step;
    g.beginPath(); g.strokeStyle = color; g.lineWidth = 1.4;
    for(let i = 0; i < arr.length; i++){
      const x = off + i * step, y = h - 2 - (arr[i] / max) * (h - 6);
      if(i) g.lineTo(x, y); else g.moveTo(x, y);
    }
    g.stroke();
  }
  line(HIST.dl, '#00ff41');
  line(HIST.ul, '#22d3ee');
}
function render(j){
  document.getElementById('clk').textContent = new Date().toLocaleTimeString('zh-CN', {hour12:false});
  document.getElementById('src').textContent = j.src || '-';
  const items = j.items || [];
  const ok = items.length && j.age < 6;
  document.getElementById('dot').className = 'live' + (ok ? '' : ' bad');
  document.getElementById('stat').textContent = ok
      ? ('LINK OK · ' + items.length + ' CH · ' + j.age.toFixed(1) + 's')
      : (j.err ? 'NO DATA' : 'STALE');
  document.getElementById('cnt').textContent = items.length + ' CHANNELS';
  if(!ok){
    document.getElementById('core').innerHTML =
      '<div class="warn"><b>[!] 没有数据</b><br>' + esc(j.err || 'AIDA64 可能没在运行。') + '</div>';
    for(const id of ['p-temp','p-pwr','p-fan','rest']) document.getElementById(id).innerHTML = '';
    return;
  }
  const byId = {}, groups = {};
  for(const it of items){
    byId[it.id] = it;
    (groups[it.group] = groups[it.group] || []).push(it);
  }

  let core = '';
  for(const spec of PANELS) core += '<div class="panel">' + corePanel(spec, byId) + '</div>';
  core += '<div class="panel">' + netPanel(byId) + '</div>';
  document.getElementById('core').innerHTML = core;

  const temps = groups['温度'] || [];
  let tmax = null;
  for(const it of temps) if(it.num && (tmax === null || it.num > tmax)) tmax = it.num;
  listPanel('p-temp', 'TEMPERATURE' + (tmax !== null ? ' <em>MAX ' + tmax + ' °C</em>' : ''),
            temps, false);

  const pwrs = groups['功耗'] || [];
  let psum = 0;
  for(const it of pwrs) if(it.num) psum += it.num;
  listPanel('p-pwr', 'POWER <em>' + Math.round(psum) + ' W</em>', pwrs, true);
  listPanel('p-fan', 'FAN', groups['风扇'] || [], true);

  let rest = '';
  for(const g of ORDER){
    if(g === '温度' || g === '功耗' || g === '风扇') continue;
    const arr = groups[g];
    if(!arr || !arr.length) continue;
    rest += '<div class="panel"><h2>' + esc(g) + '<em>' + arr.length + '</em></h2><div class="cols">';
    for(const it of arr){
      rest += '<div class="brow"><div class="bt"><span class="n">' + esc(it.label) + '</span>'
            + '<span class="v" style="color:' + colorOf(it) + '">' + valHtml(it) + '</span></div></div>';
    }
    rest += '</div></div>';
  }
  document.getElementById('rest').innerHTML = rest;
  drawSpark();
}
async function tick(){
  try{
    const r = await fetch('/data', {cache:'no-store'});
    render(await r.json());
  }catch(e){
    document.getElementById('dot').className = 'live bad';
    document.getElementById('stat').textContent = 'LINK DOWN';
  }
}
document.getElementById('tg').onclick = function(){
  const el = document.getElementById('rest');
  const hid = el.className === 'hidden';
  el.className = hid ? '' : 'hidden';
  this.textContent = hid ? '- ALL DATA' : '+ ALL DATA';
};
tick(); setInterval(tick, 1000);
window.addEventListener('resize', drawSpark);
</script>
</body></html>
"""


def make_handler(port, weather=None):
    from http.server import BaseHTTPRequestHandler

    class H(BaseHTTPRequestHandler):
        server_version = 'DeskMon/1.0'

        def _send(self, code, body, ctype):
            if isinstance(body, str):
                body = body.encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            try:
                self.wfile.write(body)
            except Exception:
                pass

        def do_GET(self):
            p = self.path.split('?')[0]
            if p in ('/', '/index.html'):
                self._send(200, PAGE, 'text/html; charset=utf-8')
            elif p == '/data':
                self._send(200, json.dumps(snapshot(), ensure_ascii=False), 'application/json; charset=utf-8')
            elif p == '/health':
                self._send(200, 'ok', 'text/plain; charset=utf-8')
            elif p == '/weather' and weather is not None:
                self._send(200, json.dumps(weather.snapshot(), ensure_ascii=False),
                           'application/json; charset=utf-8')
            else:
                self._send(404, 'not found', 'text/plain; charset=utf-8')

        def log_message(self, *a):
            pass

    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--host', default='0.0.0.0')
    ap.add_argument('--port', type=int, default=8777)
    ap.add_argument('--probe', action='store_true')
    a = ap.parse_args()

    if a.probe:
        items, err, src = read_aida()
        print('src =', src or '(无)')
        print('err =', err or '(无)')
        if items:
            print('共 %d 项:' % len(items))
            for it in items:
                print('  %-16s %-28s %s' % (it['id'], it['label'], it['value']))
        else:
            print('(没有数据)')
            print('共享内存:', read_smem()[1])
            for root, path in REG_CANDIDATES:
                vals = _read_values(root, path)
                print('  %-62s %s' % (path, ('存在 %d 个值' % len(vals)) if vals else '不存在'))
        return 0

    threading.Thread(target=sampler, daemon=True).start()

    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import weather_service

    def weather_loop():
        while True:
            try:
                weather_service.refresh()
            except Exception:
                pass
            time.sleep(weather_service.REFRESH_SECONDS)

    threading.Thread(target=weather_loop, daemon=True).start()
    print('天气与空气质量: Open-Meteo，位置取自本机 IP（直连，绕开代理）', flush=True)

    import display_wake
    threading.Thread(target=display_wake.watch, daemon=True).start()
    print('显示器唤醒跟随: 已启动（台式机亮屏 -> 笔记本同步亮屏）', flush=True)

    from http.server import ThreadingHTTPServer
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(a.port, weather_service))
    print('DeskMon 已启动: http://%s:%d/  (Ctrl+C 退出)' % (a.host, a.port), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
