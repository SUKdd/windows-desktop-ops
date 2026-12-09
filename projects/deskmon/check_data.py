# -*- coding: utf-8 -*-
"""本地拉一次 /data，检查字段和单位是否正常。绕开本机代理。"""
import json, urllib.request, sys

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
url = sys.argv[1] if len(sys.argv) > 1 else 'http://127.0.0.1:8777/data'
j = json.loads(opener.open(url, timeout=15).read().decode('utf-8'))

print('host  =', j.get('host'))
print('src   =', j.get('src'))
print('age   =', j.get('age'))
print('err   =', j.get('err'))
items = j.get('items') or []
print('项数  =', len(items))

groups = {}
for it in items:
    groups.setdefault(it['group'], []).append(it)
print('\n分组统计:')
for g in ['负载','频率','内存','显卡','温度','风扇','电压','电流','功耗','存储','网络','系统','时间','其他']:
    if g in groups:
        print('  %-4s %3d 项' % (g, len(groups[g])))

print('\n关键指标:')
for i in ['TCPU','TCPUPKG','SCPUUTI','SCPUCLK','PCPUPKG','TGPU1','SGPU1UTI','PGPU1',
          'FCPU','SMEMUTI','SUPTIME','SNIC6DLRATE','SDESKRES','SMEMSPEED','SGPU1BUSTYP']:
    for it in items:
        if it['id'] == i:
            print('  %-14s %-18s num=%-10s unit=%s' % (i, it['label'], it['num'], repr(it['unit'])))
            break

print('\n单位异常检查（num 有值但 unit 明显是垃圾）:')
bad = [it for it in items if it['num'] is not None and it['unit'] and
       any(c.isdigit() for c in it['unit'])]
if bad:
    for it in bad[:20]:
        print('  !! %-16s %-22s %s | unit=%r' % (it['id'], it['label'], it['value'], it['unit']))
else:
    print('  无')

print('\n温度分组前 6 项:')
for it in (groups.get('温度') or [])[:6]:
    print('  %-14s %-20s %s%s' % (it['id'], it['label'], it['value'], it['unit']))
