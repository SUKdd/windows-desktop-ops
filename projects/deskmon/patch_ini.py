# -*- coding: utf-8 -*-
"""
给 aida64.ini 打补丁：打开 AIDA64 的「数据出口」，并指定要发布的传感器项。

原理（从 AIDA64 自带的桌面小工具 aida64.js 里挖出来的）：
    HKCU\\Software\\FinalWire\\AIDA64\\VistaSidebar\\List        = "ID1,ID2,..."
    HKCU\\Software\\FinalWire\\AIDA64\\VistaSidebar\\Label.<ID>  = 中文名
    HKCU\\Software\\FinalWire\\AIDA64\\VistaSidebar\\Value.<ID>  = 当前值
    HKCU\\Software\\FinalWire\\AIDA64\\VistaSidebar\\Style.<ID>  = 该值的颜色样式
所以只要打开 HWMonEnableVSB，并把想要的项 VSBItem_<ID> 置为 <SHOW>1</SHOW>，
AIDA64 就会每秒把这些值写进注册表 —— 我们直接读就行。

用法：
    python patch_ini.py --dry-run     # 只分析并报告，不写文件
    python patch_ini.py --apply       # 真正打补丁（需要管理员权限，因为 ini 在 Program Files）
"""
import argparse, os, re, shutil, sys, time

INI = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.ini'

# 要发布到注册表的传感器项（ID 已在本机 aida64.ini 里逐个核对存在）
IDS = []
IDS += ['STIME', 'SUPTIME', 'SCPUUTI', 'SUSEDMEM', 'SFREEMEM', 'SUSEDVIRTMEM', 'SFREEVIRTMEM', 'SPROCESSES']
IDS += ['SGPU1UTI', 'SGPU1CLK', 'SGPU1MEMCLK', 'SGPU1USEDDEMEM', 'SGPU1USEDDYMEM', 'SGPU1PWRCTRL']
IDS += ['TMOBO', 'TCPU', 'TCPUSOCK', 'TCPUPKG', 'TGPU1', 'TGPU1MEM', 'TGPU1HOT',
        'TDIMM1', 'TDIMM2', 'TDIMM3', 'TDIMM4']
IDS += ['THDD%d' % i for i in range(1, 13)]
IDS += ['FCPU', 'FSYS', 'FGPU1', 'FGPU1PWM']
IDS += ['VCPU', 'VCPUAUX', 'VCPUVID', 'VCPUVDDA', 'VCPUVDDQ', 'V3VSB', 'V5VSB', 'VBAT',
        'VGPU1', 'VGPU1MEM', 'VCPU1DIMM']
IDS += ['PCPU', 'PCPUPKG', 'PGPU1', 'PGPU1TDPP']
for _n in range(1, 9):
    IDS += ['SNIC%d%s' % (_n, s) for s in ('DLRATE', 'ULRATE', 'TOTDL', 'TOTUL', 'CONNSPD')]
IDS = list(dict.fromkeys(IDS))          # 去重保序

ENABLES = {
    'HWMonEnableVSB': '1',          # ← 主通道：把值写进注册表 VistaSidebar
    'HWMonEnableRegistry': '1',     # 备用通道
    'HWMonEnableWMI': '1',          # 备用通道
    'HWMonEnableSharedMem': '1',    # 备用通道
}


def patch(text):
    """返回 (新文本, 报告)"""
    rep = []
    # 1) 打开各输出开关
    for k, v in ENABLES.items():
        re_k = re.compile(r'(?m)^' + k + r'=([^\r\n]*)')
        if re_k.search(text):
            old = re_k.search(text).group(1)
            text = re_k.sub('%s=%s' % (k, v), text, count=1)
            rep.append('%s: %s -> %s' % (k, old, v))
        else:
            text = re.sub(r'(?m)^(\[Generic\]\r?\n)', r'\g<1>' + '%s=%s\r\n' % (k, v), text, count=1)
            rep.append('%s: (新增) -> %s' % (k, v))

    # 2) 把想要的项 VSBItem_<ID> 的 <SHOW> 置 1
    want = set(IDS)
    stat = {'already': 0, 'flipped': 0, 'missing': []}
    re_line = re.compile(r'(?m)^VSBItem_([^\r\n=]+)=([^\r\n]*)')

    def on_line(m):
        key, val = m.group(1), m.group(2)
        if key not in want:
            return m.group(0)
        if '<SHOW>1</SHOW>' in val:
            stat['already'] += 1
            return m.group(0)
        if '<SHOW>0</SHOW>' in val:
            stat['flipped'] += 1
            return 'VSBItem_%s=%s' % (key, val.replace('<SHOW>0</SHOW>', '<SHOW>1</SHOW>', 1))
        stat['flipped'] += 1
        return 'VSBItem_%s=<SHOW>1</SHOW>%s' % (key, val)

    text = re_line.sub(on_line, text)
    seen = set(m.group(1) for m in re_line.finditer(text))
    stat['missing'] = [i for i in IDS if i not in seen]
    rep.append('VSBItem 置 SHOW=1: 新打开 %d 个，本来就是 1 的 %d 个，ID 不存在 %d 个'
               % (stat['flipped'], stat['already'], len(stat['missing'])))
    if stat['missing']:
        rep.append('  不存在的 ID: ' + ', '.join(stat['missing'][:20]))
    return text, rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true', help='真正写入（否则只 dry-run）')
    ap.add_argument('--ini', default=INI)
    ap.add_argument('--out-report', default='')
    a = ap.parse_args()

    raw = open(a.ini, 'rb').read()
    enc = 'gbk'
    try:
        text = raw.decode('gbk')
    except UnicodeDecodeError:
        enc = 'latin-1'
        text = raw.decode('latin-1')
    print('ini 大小 %d，编码按 %s 解' % (len(raw), enc))

    new, rep = patch(text)
    print('--- 补丁内容 ---')
    for r in rep:
        print('  ', r)
    print('--- 校验 ---')
    m = re.search(r'(?m)^HWMonEnableVSB=(.*)$', new)
    print('  HWMonEnableVSB =', m.group(1) if m else '(缺失)')
    n1 = len(re.findall(r'(?m)^VSBItem_[^\r\n=]+=<SHOW>1</SHOW>', new))
    print('  VSBItem_ 以 <SHOW>1 开头的行数 =', n1)
    print('  行数 %d -> %d（应相等）' % (text.count('\n'), new.count('\n')))

    if not a.apply:
        print('\n[dry-run] 未写文件。加 --apply 才写入。')
        return 0

    stamp = time.strftime('%Y%m%d_%H%M%S')
    bak = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_backup', 'aida64.ini.' + stamp)
    os.makedirs(os.path.dirname(bak), exist_ok=True)
    shutil.copy2(a.ini, bak)
    print('\n已备份 ->', bak)

    with open(a.ini, 'wb') as f:
        f.write(new.encode(enc, 'replace'))
    print('已写入 ini')
    if a.out_report:
        with open(a.out_report, 'w', encoding='utf-8') as f:
            f.write('\n'.join(rep) + '\nBACKUP=' + bak + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
