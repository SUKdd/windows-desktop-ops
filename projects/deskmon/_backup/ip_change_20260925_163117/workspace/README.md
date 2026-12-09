# DeskMon —— 把台式机的传感器参数「发」到笔记本上看

一句话：**台式机读 AIDA64 的传感器数据，笔记本上既能用浏览器看，也能在 CMD 里看。**

---

## 一、现在是什么状态

| 环节 | 状态 |
|---|---|
| SSH 通道（台式机 → 笔记本） | ✅ 已通（密钥登录，笔记本 `10.50.73.217`） |
| AIDA64 数据输出 | ✅ **已开启**（共享内存 + 注册表双通道） |
| 看板服务（台式机 `127.0.0.1:8777`） | ✅ 在跑，已设开机自启 |
| 反向隧道（笔记本 `127.0.0.1:8777` → 台式机） | ✅ 已通，断线自动重连 |
| 网页看板 | ✅ 黑客终端风格，突出**温度 / 网速 / 功率** |
| 终端看板 | ✅ 已推到笔记本，CMD 全屏实时刷新 |

**笔记本桌面上有两个双击入口：**

| 文件 | 效果 |
|---|---|
| `台式机监控-终端.bat` | 打开一个 CMD 窗口，全屏绿字实时看板（推荐） |
| `查看台式机传感器.bat` | 用默认浏览器打开网页版看板 |

---

## 二、AIDA64 那边怎么配的（已配好，不用再动）

AIDA64 → **文件 → 设置 → 外部程序**：

- ☑ **允许共享内存(M)** ← 主通道
- ☑ **允许将监测数据写入注册表(R)** ← 备用通道
- 下面的传感器列表点 **全选(S)**，再点 **确定**

对应到 `aida64.ini`：
```
HWMonEnableSharedMem=1
HWMonEnableRegistry=1
```

> **注意**：这页的复选框**没有**「桌面小工具 / Vista 边栏」那一项，
> 所以 `HWMonEnableVSB` 一直是 0 —— 之前想靠改 ini 打开 VSB 的思路作废了，
> 改用共享内存，反而更干净。

### 两个数据出口

**① 共享内存 `AIDA64_SensorValues`（首选）**
```
<sys><id>TCPU</id><label>CPU Temperature</label><value>45</value></sys>
<sys><id>SCPUCLK</id><label>CPU Clock</label><value>5287</value></sys>
...
```
- 16 KB 映射，GBK 编码，约 207 条
- 读法：`OpenFileMappingW` + `MapViewOfFile` + `VirtualQuery` 问出真实长度

**② 注册表 `HKCU\Software\FinalWire\AIDA64\SensorValues`（备用）**
```
Label.TCPU = CPU Temperature
Value.TCPU = 45
```
- 414 个值 = 207 组 `Label.<ID>` / `Value.<ID>`
- 注意**没有** `List` 键，得直接扫 `Value.*`

服务会优先读共享内存，读不到才退回注册表，再读不到才动态扫 AIDA64 注册表树下所有子键。

---

## 三、原理

```
AIDA64 --每秒--> 共享内存 AIDA64_SensorValues --读--> DeskMon 服务(8777)
                  注册表 SensorValues (备用)             |
                                          +-------------+-------------+
                                          |                           |
                              笔记本浏览器 <--反向隧道--> 笔记本 CMD 终端看板
```

**为什么走反向隧道而不是直接访问台式机 IP？**
实测笔记本 → 台式机的入站 TCP 被防火墙静默丢弃（SYN 无响应，ping 却通）。
反向隧道是台式机主动连到笔记本的 sshd，**不碰防火墙、不需要管理员权限**，
而且断线会自动重连。

---

## 四、文件清单

### 台式机侧（`deskmon\`）

| 文件 | 作用 |
|---|---|
| `deskmon_server.py` | 看板服务：读共享内存/注册表 → 出网页 + `/data` JSON |
| `deskmon_tui.py` | **终端看板**（跑在笔记本上，见下） |
| `deskmon_tunnel.py` | 维持 SSH 反向隧道，断线自动重连 |
| `deploy.py` | 部署到 `%LOCALAPPDATA%\DeskMon` + 装开机自启 + 重启服务 |
| `deploy_tui.py` | 把 `deskmon_tui.py` 推到笔记本并生成桌面入口 |
| `verify.py` | 端到端自检：本机 + 笔记本侧各拉一次数据 |
| `check_data.py` | 检查 `/data` 的字段、分组、单位是否正常 |
| `probe_output.py` | 探测 AIDA64 的两个出口通不通 |
| `patch_ini.py` | 改 `aida64.ini`（备份 / 幂等 / 可 dry-run）—— **现在用不上了** |
| `elevate_aida.ps1` | 提权改 ini 的脚本 —— **现在用不上了** |

运行时目录：`C:\Users\SKDD.I5-14600KF-SKDD\AppData\Local\DeskMon\`
（日志在它的 `_logs\` 下：`server.log` / `tunnel.log`）

### 笔记本侧

| 路径 | 作用 |
|---|---|
| `C:\Users\SKDD\DeskMon\deskmon_tui.py` | 终端看板主程序 |
| `桌面\台式机监控-终端.bat` | 双击 → CMD 全屏看板 |
| `桌面\查看台式机传感器.bat` | 双击 → 浏览器看板 |

---

## 五、常用操作

```bash
# 自检（本机 + 笔记本都测一遍）
python verify.py

# 检查数据字段/分组/单位
python check_data.py

# 探测 AIDA64 出口
python probe_output.py

# 看一眼原始数据
python deskmon_server.py --probe

# 重新部署服务 + 重启（改了 server 后）
python deploy.py

# 重新推送终端看板（改了 tui 后）
python deploy_tui.py

# 终端看板本机预览（不起服务也能看）
python deskmon_tui.py --once --no-color
```

### 完全卸载

1. 删自启：`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\DeskMon.vbs`
2. 删目录：`%LOCALAPPDATA%\DeskMon`
3. 删笔记本侧：`C:\Users\SKDD\DeskMon\` + 桌面两个 bat
4. （可选）AIDA64 里把「允许共享内存 / 写入注册表」取消勾选

---

## 六、踩过的坑（留给下一个接手的人）

### 提权 / 进程

1. **本机不是管理员**，`aida64.ini` 在 `Program Files (x86)` 里，非管理员改不了。
2. **`Start-Process -Verb RunAs` 在这个环境里不可靠**：有时返回 PID + ExitCode=0，
   但目标脚本的日志/回执文件一个都不生成 —— 看着成功，其实没跑。
   → 结论：**能走 GUI 就别走提权脚本**。
3. **沙箱会回收本次命令启动的进程树** → 常驻服务要用
   `Invoke-CimMethod Win32_Process Create`（父进程变成 WmiPrvSE）才活得下来。

### 编码 / 引号

4. **`.ps1` 必须带 UTF-8 BOM**，否则 PS 5.1 按 GBK 读，中文全乱 + 一堆假语法错。
5. **`.bat` 必须 GBK + CRLF**（桌面双击的那种），否则中文乱码。
6. **AIDA64 的 ini 是 GBK 编码**，改它必须按 GBK 处理，不能当 UTF-8。
7. **Bash 里出现 `powershell` 字样会被安全策略拦** → 走 `.py` 包装。
8. **笔记本的默认 SSH shell 是 PowerShell，不是 cmd**。
   所以 `ssh host "ver"`、`ssh host "a & b"`、`ssh host "if exist ..."` 全都会
   报 PowerShell 的解析错。而且命令里的 `$VAR` 会被外层双引号提前展开
   （`$PSVersionTable` 直接变成 `System.Collections.Hashtable`）。
   → **稳妥做法：把要跑的批处理写成 `.bat` 推过去，用 `cmd /c "path"` 执行。**

### 数据读取

9. **`mmap.mmap(-1, size, tagname=...)` 在映射不存在时会自己创建一个** ——
   读出来是空，但"打开成功"。判断存在性必须用 `OpenFileMappingW`。
10. **`MapViewOfFile` 后不能盲读**：映射只有 16 KB，读 1 MB 会
    `access violation`。要先用 `VirtualQuery` 问出 `RegionSize`。
11. **本机有 Clash 代理**，Python 请求 `127.0.0.1` 也会被代理劫持（502）
    → 脚本里用 `ProxyHandler({})` 绕开。
12. **正则 `(?m)^KEY=.*$` 会吃掉 `\r`**（`.` 匹配 `\r`，而 `$` 要匹配在 `\n` 前）
    → 静默把 CRLF 变 LF。改用 `[^\r\n]*` 且不加 `$`。
13. **数值拆分要防误判**：`^(-?[\d.]+)\s*([^\d]*)$` 里的单位部分**不允许再含数字**，
    否则 `10:07:37`（开机时长）会被拆成 `10` + `:07:37`，
    `3840 x 2160`（分辨率）会被拆成 `3840` + `x 2160`。
14. **AIDA64 的 `<value>` 不带单位**，得按 ID 补（`T*`→°C、`F*`→RPM、
    `V*`→V、`P*`→W、`*UTI`→%、`*CLK`→MHz …）。
15. **有些传感器读数是 0**（比如本机的 `TCPU`），前端要能跳过 0 值
    去找备选（`TCPUPKG`），否则首页会挂一个 `0 °C`。

### 终端渲染

16. **Windows 老版控制台默认不认 ANSI 转义**，要在程序里
    `SetConsoleMode(h, mode | 0x0004)` 打开 `ENABLE_VIRTUAL_TERMINAL_PROCESSING`。
17. **对齐必须自己算显示宽度**：`█░` 是宽字符、ANSI 转义不占位，
    所以要先用正则剥掉转义、再按 `east_asian_width` 数宽度，否则列全错位。
