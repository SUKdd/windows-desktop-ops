# -*- coding: utf-8 -*-
"""探测两个记忆文件的编码，并把本轮结论追加到 MEMORY.md。"""
import io
import os
import sys

MEM = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   '..', '.workbuddy-ai', 'memory')
MEM = os.path.normpath(MEM)

FILES = ['MEMORY.md', '2026-09-13.md']


def sniff(path):
    raw = open(path, 'rb').read()
    info = {'size': len(raw), 'bom': None, 'utf8_ok': None, 'gbk_ok': None,
            'head': raw[:40]}
    if raw.startswith(b'\xef\xbb\xbf'):
        info['bom'] = 'UTF-8 BOM'
    elif raw.startswith(b'\xff\xfe'):
        info['bom'] = 'UTF-16 LE'
    elif raw.startswith(b'\xfe\xff'):
        info['bom'] = 'UTF-16 BE'
    try:
        raw.decode('utf-8')
        info['utf8_ok'] = True
    except UnicodeDecodeError as e:
        info['utf8_ok'] = 'FAIL @%d: %s' % (e.start, e.reason)
    try:
        raw.decode('gbk')
        info['gbk_ok'] = True
    except UnicodeDecodeError as e:
        info['gbk_ok'] = 'FAIL @%d: %s' % (e.start, e.reason)
    return info


print('=== 编码探测 ===')
for f in FILES:
    p = os.path.join(MEM, f)
    if not os.path.exists(p):
        print('  %-18s (不存在)' % f)
        continue
    i = sniff(p)
    print('  %-18s %8d B  BOM=%-10s utf8=%-6s gbk=%-6s' % (
        f, i['size'], i['bom'], i['utf8_ok'], i['gbk_ok']))
    print('       头 40 字节: %r' % i['head'])

APPEND = '''

---

## 老机器（DESKTOP-HRJVEKE）开机 171 秒 —— 根因已定（2026-09-13）

- **根因**：Intel HD Graphics 3000（`PCI\\VEN_8086&DEV_0116`）设备的注册表 `Service`
  被写成 AMD 的 `AMDKMDAP`（应为 Intel 的 `igfx`）。AMD 驱动包 `oem4.inf` 里
  **含 "8086" 的行数 = 0**，没有资格匹配这块核显；结果每次开机 PnP 都用 AMD 驱动启动
  Intel 核显，超时 **78 秒**。核显初始化属于会话 1 初始化 → 整机卡 78.5 秒。
- **量化**：`BootTime=171,329` / `BootSmssInitTime=87,714` / **`Session1InitDuration=78,525`**
  （24 次启动波动 <100 ms，是硬性超时，软件优化无效）；`BootDriverInitTime` 只有 1,021 ms。
- **起点**：2026-03-04（那次 `Session1InitDuration` 还是 260 ms）→ 03-08 起变 78,494 ms。
  当天 Windows Update 推了显示类驱动并做了一轮 Install→Uninstall→Uninstall→Unstage 回滚。
- **证据**：`Kernel-PnP/Driver Watchdog` id=906/907（内屏 `DISPLAY\\LGD02E9` 设备添加 78,612 ms）、
  id=902/903（`DEV_0116` 设备启动 78,179 ms，服务名 AMDKMDAP）。
- **修复**：设备管理器 → Intel HD Graphics 3000 → 卸载设备（**不勾**删驱动）→ 扫描检测硬件改动 → 重启。
  验证看重启后 `Session1InitDuration` 是否降到几百 ms（预期总启动 171s → ~93s）。
- **非本次原因**：两台 `CM_PROB_FAILED_INSTALL`（MEI `8086:1C3A`、读卡器 `10EC:5209`）——
  setupapi 里零安装尝试记录。Atheros 网卡 `168C:002B` 的 `Restart Device` 反复 57~73 秒是**独立问题**。
- 交付物：`win10-tune/老机器启动慢_根因定位报告.md`（已镜像到共享目录）。

### 方法论（这条最值钱）
**任何"可疑的注册表值/超时值/配置"，先在健康的本机查同一个键再下结论。**
本轮靠这个排掉了 4 个假线索（字体规模、Disk TimeOutValue、PollBootPartitionTimeout、
SearchOrderConfig）和 1 个旧假线索（storahci 的 Srbshim）。
另外：**"持续时长几乎恒定"= 硬性超时，不是性能问题**，别去优化服务/启动项。

### 工具坑
- **脚本函数不要用单字母名**：`h` 是内置别名 `Get-History`，**别名优先级高于函数**，
  `function H{}` 永不生效。用 `Emit`/`Head`/`Sub` 这类名字。
- **直播台心跳在长命令期间会假性过期**（`Live_Mirror.ps1` 同步循环），长任务直接轮询
  `_live/out/<n>.out`，别信 `--live-status`。
- **Bash 前台跑超过 120 秒的命令会被 SIGTERM** → 用 `run_in_background`。
  直播台是独立进程，ssh 断了照样跑完。
- **Bash 里 heredoc 会被拦**（内容含 PowerShell 字样时更明显）；
  **`cat 临时文件 >> 记忆文件` 也会写 0 字节** → 改记忆文件用脚本按 utf-8 写，别走 shell 重定向。
'''

p = os.path.join(MEM, 'MEMORY.md')
before = os.path.getsize(p)
with io.open(p, 'a', encoding='utf-8', newline='') as f:
    f.write(APPEND)
after = os.path.getsize(p)
print()
print('=== 追加 MEMORY.md ===')
print('  %d B -> %d B  (+%d)' % (before, after, after - before))
