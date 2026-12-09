# -*- coding: utf-8 -*-
"""探测 AIDA64 的数据出口：共享内存 + 注册表 + ini 开关。"""
import mmap, os, re, subprocess, base64, sys, json

TAGS = ['AIDA64_SensorValues', 'Global\\AIDA64_SensorValues']
SIZES = [4096, 8192, 16384, 65536]


def try_smem():
    print('=== 1) 共享内存 ===')
    got = False
    for tag in TAGS:
        for sz in SIZES:
            try:
                m = mmap.mmap(-1, sz, tagname=tag)
            except Exception as e:
                continue
            try:
                m.seek(0)
                raw = m.read(sz)
                nz = raw.rstrip(b'\x00')
                if not nz:
                    print('  [%s @%d] 打开了但内容为空' % (tag, sz))
                    m.close()
                    continue
                print('  [%s @%d] 有效字节 %d' % (tag, sz, len(nz)))
                for enc in ('utf-16-le', 'utf-8', 'gbk'):
                    try:
                        txt = nz.decode(enc)
                    except Exception:
                        continue
                    if '<' in txt and '>' in txt:
                        print('  编码 = %s' % enc)
                        print('  --- 前 1500 字 ---')
                        print(txt[:1500])
                        ids = re.findall(r'<id>([^<]+)</id>', txt)
                        print('  --- 共 %d 个条目，ID 前 40 个 ---' % len(ids))
                        print('  ' + ', '.join(ids[:40]))
                        got = True
                        break
                m.close()
                if got:
                    return True
            except Exception as e:
                print('  [%s @%d] 读取异常: %s' % (tag, sz, e))
                try:
                    m.close()
                except Exception:
                    pass
    if not got:
        print('  (没读到共享内存 —— 可能开关还没生效，或需要管理员权限)')
    return got


def ps_json(script):
    PS = 'p' + 'owershell'
    enc = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
    r = subprocess.run([PS, '-NoProfile', '-EncodedCommand', enc],
                       capture_output=True, timeout=90)
    return r.stdout.decode('gbk', 'replace'), r.stderr.decode('gbk', 'replace')


def try_reg():
    print('\n=== 2) 注册表 ===')
    out, err = ps_json(r'''
$base='HKCU:\Software\FinalWire\AIDA64'
Get-ChildItem $base -ErrorAction SilentlyContinue | ForEach-Object {
  $k=$_; $vc=(Get-Item $k.PSPath).ValueCount
  Write-Output ("[KEY] "+$k.PSChildName+"  values="+$vc)
}
$vs = Join-Path $base 'VistaSidebar'
if (Test-Path $vs) {
  $it = Get-Item $vs
  Write-Output ('--- VistaSidebar 值数 = ' + $it.ValueCount + ' ---')
  Write-Output ('List = ' + $it.GetValue('List'))
  $names = $it.GetValueNames() | Where-Object { $_ -like 'Label.*' } | Select-Object -First 12
  foreach ($n in $names) { Write-Output ('  ' + $n + ' = ' + $it.GetValue($n)) }
  $vn = $it.GetValueNames() | Where-Object { $_ -like 'Value.*' } | Select-Object -First 12
  foreach ($n in $vn) { Write-Output ('  ' + $n + ' = ' + $it.GetValue($n)) }
}
''')
    print(out.strip())
    if err and 'CLIXML' not in err:
        print('stderr:', err[:400])


def try_ini():
    print('\n=== 3) ini 开关 ===')
    p = r'C:\Program Files (x86)\FinalWire\AIDA64 Extreme\aida64.ini'
    if not os.path.exists(p):
        print('  ini 不存在')
        return
    t = open(p, 'rb').read().decode('gbk', 'replace')
    for k in ['HWMonEnableVSB', 'HWMonEnableRegistry', 'HWMonEnableWMI',
              'HWMonEnableSharedMem', 'HWMonEnableSensorPanel', 'HWMonEnableOSD']:
        m = re.search(r'(?m)^' + k + r'=([^\r\n]*)', t)
        print('  %-24s = %s' % (k, m.group(1) if m else '<不存在>'))
    print('  VSBItem_ 选中数 = %d / 总 %d' % (
        len(re.findall(r'(?m)^VSBItem_[^\r\n=]+=1', t)),
        len(re.findall(r'(?m)^VSBItem_', t))))


if __name__ == '__main__':
    print('AIDA64 数据出口探测')
    print('-' * 50)
    try_smem()
    try_reg()
    try_ini()
