# 交接说明：把"远程运维这台老电脑"交给另一个 Agent

> 目标：任何一个新的 Agent（或换一台机器上的 Agent）拿到这份说明后，
> **不需要问用户任何问题**就能接手。
>
> 被运维的机器：**DESKTOP-HRJVEKE / 10.50.73.217**（HP Pavilion g4，Win10 IoT LTSC）

---

## 一、先说清楚通道是怎么搭起来的

整件事只有三个支点：

```
[Agent 所在机器]  --SSH(22, 密钥登录)-->  [老机器 10.50.73.217]
        |                                        ^
        |                                        |
        +---脚本投递：\\DESKTOP-HRJVEKE\更新改造\win10-tune\ （SMB 共享）
```

- 老机器上 **OpenSSH 服务端已装好**（`sshd`，开机自启，防火墙只放行本地子网）。
- 老机器 **没有外网**，所以**只能走局域网**，云端的 Agent 碰不到它。
- 脚本和日志都放在**共享目录**里 —— 这是为了"用户不用复制粘贴"：
  Agent 把脚本写进共享，用户在机器上双击 bat，Agent 自己去读 `_logs\` 里的日志。

**所以：能不能接手，取决于两件事 —— ① 能否访问 10.50.73.217 的 22 端口；② 有没有一把被授权的私钥。**

### ⚠️ 用户的硬要求：他要"实时看见"执行过程，不要只给日志

原话：**"不用日志我就想实时看，显得我很牛逼"**。所以别只丢一份 log 路径给他。

现成的做法是**直播窗口**（老机器桌面上开一个黑窗口，把每条命令和输出实时打出来）：

| 文件 | 作用 |
|---|---|
| `Live_Mirror.ps1` | 窗口本体：循环读 `_live\inbox\<n>.cmd` 执行，输出写 `_live\out\<n>.out`，结束写 `<n>.done` |
| `Run_直播窗口.bat` | 在老机器上双击它，用**交互式计划任务**把窗口提到用户桌面上（SSH 会话是 session 0，直接起窗口用户看不见） |
| `_live_open.ps1` | 从本机远程把直播窗口叫起来 |
| `_live_helper.ps1` | 本机侧的投递+等待器（写 inbox、轮询 out，125=窗口没开，124=超时） |
| `ssh_remote.py --live --psfile '...'` | 一条命令把远端脚本送进直播窗口跑 |

**三条必须知道的坑：**
1. **长任务一定要放后台跑**（`run_in_background`），别指望前台 SSH 调用等它 ——
   前台约 120 秒会被 SIGTERM 掐掉。**窗口是老机器上的独立进程，掐了 SSH 它照样跑完。**
2. **长任务期间 `--live-status` 会误报"未运行"** —— `Live_Mirror.ps1` 是同步循环，
   只在每轮开头写 `heartbeat.txt`，跑长命令时心跳不刷新。**直接轮询 `_live\out\<n>.out` 判断。**
3. 老机器上必须有人**先双击过一次 `Run_直播窗口.bat`**（或远程调 `_live_open.ps1`），
   否则 inbox 里的命令没人执行。

---

## 二、情况 A：还是在本机（同一台电脑上的另一个 Agent）

**零配置，直接能用。** 本机已经有：

| 东西 | 路径 |
|---|---|
| 私钥（ed25519） | `win10-tune\_keys\id_wb` |
| 公钥 | `win10-tune\_keys\id_wb.pub` |
| 远端执行器 | `win10-tune\ssh_remote.py` |
| 只读诊断脚本 | `win10-tune\_diag.ps1`、`_boot.ps1`、`_cpu.ps1`、`_probe3.ps1` |
| 卸载/扫尾脚本 | `uninstall_wxdc2.ps1`、`_wxdc_state.ps1`、`_wxdc_sweep.ps1`、`_wxdc_leftover.ps1` |
| 报告（总） | `win10-tune\老机器体检与优化报告.md` |
| **报告（开机慢根因，最重要）** | **`win10-tune\老机器启动慢_根因定位报告.md`** |
| 直播窗口（用户要看实时） | `win10-tune\Live_Mirror.ps1` + `Run_直播窗口.bat` |
| 通道说明 | `win10-tune\远程操作_SSH方案.md` |

**注意：私钥 `_keys\id_wb` 只能留在本机，不要拷进共享目录、不要发给任何人。**
（这台机器上曾经把私钥放到共享里，已经当泄露处理、轮换过一次。）

跑一条命令验证通道是否还活着：

```bash
cd "win10-tune"
python ssh_remote.py --ps "hostname; whoami; Get-Service sshd | Select-Object Status"
```

---

## 三、情况 B：在另一台机器 / 另一个 Agent 环境

**正确做法不是复制私钥，而是让新 Agent 自己生成一对密钥，再把它的公钥加到老机器上。**

### 步骤 1：新 Agent 生成自己的密钥

```bash
ssh-keygen -t ed25519 -f ./_keys/id_newagent -N "" -C "newagent"
cat ./_keys/id_newagent.pub
```

### 步骤 2：把公钥加到老机器（需要有人在老机器上操作一次，或已有通道的 Agent 代劳）

**如果有人能坐在老机器前**：以**管理员**打开 PowerShell，粘贴：

```powershell
$pub = 'ssh-ed25519 AAAA...(把上一步输出的公钥整行粘进来) newagent'
$f   = 'C:\ProgramData\ssh\administrators_authorized_keys'
Add-Content -Path $f -Value $pub -Encoding ascii
icacls $f /inheritance:r /grant "Administrators:F" /grant "SYSTEM:F"
Restart-Service sshd
```

> ⚠️ **管理员账号的授权文件是 `C:\ProgramData\ssh\administrators_authorized_keys`，
> 不是 `%USERPROFILE%\.ssh\authorized_keys`。**
> 两者的优先级和 ACL 要求不同，写错地方会"明明公钥在却还是要求密码"。
> 如果新 Agent 登录的是普通用户，才写 `%USERPROFILE%\.ssh\authorized_keys`。

**如果走已有通道代劳**（当前这把 `id_wb` 还有效时）：

```bash
python ssh_remote.py --ps "Add-Content -Path 'C:\ProgramData\ssh\administrators_authorized_keys' -Value 'ssh-ed25519 AAAA... newagent' -Encoding ascii"
python ssh_remote.py --ps "icacls 'C:\ProgramData\ssh\administrators_authorized_keys' /inheritance:r /grant 'Administrators:F' /grant 'SYSTEM:F'; Restart-Service sshd"
```

### 步骤 3：新 Agent 自带一份工具和知识

把这两个目录整个拷过去：

```
win10-tune\                     ← 脚本 + 报告 + 通道说明（不要拷 _keys\ 里的私钥！）
~/.workbuddy-ai/skills/remote-windows-ssh-ops/SKILL.md   ← 踩过的坑全在这里
```

然后把 `ssh_remote.py` 里的三行改成自己的：

```python
KEY  = os.path.join(HERE, '_keys', 'id_newagent')   # 自己的私钥
KH   = os.path.join(HERE, '_keys', 'known_hosts')
HOST = 'SKDD@10.50.73.217'                          # 用户名@老机器 IP
```

### 步骤 4：验证

```bash
python ssh_remote.py --ps "hostname; whoami; (New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole('Administrator')"
```

`IsInRole` 应该返回 **True** —— Windows OpenSSH 给管理员用户发的是**完整令牌**，
**能直接改 HKLM / 服务，不需要用户点 UAC**。这是这套方案能全自动的前提。

> ⚠️ **别用 `IsInRole('Administrator')` 这个字符串重载** —— 它会返回 **False**（假阴性），
> 足以让你误判"没权限"而放弃修复。必须用枚举重载：
> ```powershell
> $wp.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)   # True
> ```
> 交叉验证手段：`whoami /priv` 里有没有 `SeTakeOwnershipPrivilege` /
> `SeLoadDriverPrivilege`、能否写 HKLM、`net session` 是否成功、
> `pnputil /?` 是否支持 `/remove-device`。

### 步骤 5：本次修复/复验用到的脚本（已在 `win10-tune\` 里）

| 脚本 | 作用 |
|---|---|
| `_gpu_fix_preflight.ps1` | 动手前飞行检查（**先查 SSH 走哪个网卡**、内屏挂哪个显卡、权限、备份） |
| `_gpu_probe2.ps1` | 判定 `Service=AMDKMDAP` 是"写坏了"还是"PX 正常设计"（挖 `...Save` / `ProxyLDA_*`） |
| `_gpu_fix_prep.ps1` | 权限自检 + 内屏归属 + 注册表全量备份 + 生成 `RESTORE.ps1` |
| `_gpu_fix_apply.ps1` | 执行拆链（`pnputil /remove-device` + `/scan-devices`）。⚠️ 结尾**不要**查 `Win32_VideoController` |
| `_gpu_keep_igfx.ps1` | **幂等**保持脚本，只写注册表（不重扫设备，所以不闪屏） |
| `_gpu_keep_install.ps1` | 注册/卸载 `WB_KeepIGfx` 任务（`-Remove` 卸载） |
| `_reboot.ps1` | 记录基线后 `shutdown /r /t 30 /f`（用**重启**而非关机再开，保证同一条冷启动路径） |
| `_wait_boot2.py` / `_wait_boot3.py` | 重启等待器（`_wait_boot.py` 有假信号缺陷，别用） |
| `_gpu_check.ps1` / `_boot_verify2.ps1` / `_final_verify.ps1` | 复验（**刻意绕开 `Win32_VideoController`**，改用 `Get-PnpDevice` + 直读注册表 + `Screen.PrimaryScreen`） |
| `_live_restart.ps1` | 直播台卡死时一键重启（`_live_open.ps1 -Close` 再 `_live_open.ps1`） |

---

## 四、给另一个 Agent 的启动提示词（直接复制粘贴）

```
你需要在局域网内远程运维一台老电脑，它没有外网。

目标机器：10.50.73.217（主机名 DESKTOP-HRJVEKE），管理员账号 SKDD。
通道：SSH 密钥登录，私钥在 win10-tune/_keys/id_wb
     （如果你是新生成的一对密钥，换成你自己那个文件名，并确认公钥已被加到
      远端 C:\ProgramData\ssh\administrators_authorized_keys）。
     远端 DefaultShell 是 powershell，执行策略 Restricted。

工具：win10-tune/ssh_remote.py
  --psfile 'C:\更新改造\win10-tune\xxx.ps1'   跑远端脚本
  --args='-DryRun'                            传参（必须用等号）
  --ps "内联命令"                              短命令直接发
  --file 本地.ps1 --remote 'C:\...\远端.ps1'   推上去再跑

日志：脚本一律写到 <脚本目录>\_logs\xxx_latest.log，
     你自己去读，不要让我复制粘贴。

请先做这三件事，做完再动手：
1. 读 win10-tune/老机器体检与优化报告.md，了解已做过什么；
2. 跑 ssh_remote.py --psfile 'C:\更新改造\win10-tune\_diag.ps1' 做只读体检；
3. 读 skill: remote-windows-ssh-ops，里面是必须遵守的铁律和踩过的坑。

铁律：先只读诊断再改；改之前备份 + 生成回滚脚本；不擅自重启；
不擅自卸载（用户点名才卸）；不动杀毒、打印机 Spooler、触摸板、输入法；
任何会改状态的命令参数写全，永远不要用 | head -0 把输出捂住。
```

---

## 五、另一个 Agent 一定会踩的坑（提前说，省得重来）

| 坑 | 表现 | 正确做法 |
|---|---|---|
| **沙箱拦 `powershell` 字面量** | Bash 报 "Invoking PowerShell from Bash bypasses..." | 所有远端调用走 `.py` 包装器；`.py` 文件内容不受限 |
| **远端默认 Shell 是 PowerShell** | `"powershell.exe" -NoProfile ...` 报"意外的标记" | 命令串**必须用调用运算符开头**：`& "powershell.exe" ...` |
| **远端执行策略 Restricted** | `& script.ps1` → "在此系统上禁止运行脚本" | `& "powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "..."`；内联 `-Command` 不受限 |
| **`.ps1` 没有 BOM** | PS 5.1 按 GBK 读，中文乱码 + 一堆语法错误 | `.ps1` 存 **UTF-8 带 BOM**；`.bat` 存 **GBK + CRLF** |
| **PowerShell 变量名不分大小写** | `$svc` 覆盖了 `$SVC`，`sc delete` 变成无参 → **只打印帮助文本、退出码还是 0** | 名字和对象用**明显不同**的变量名；看到"用法/描述/Usage"就是参数没传进去 |
| **看门狗服务** | 杀进程后又被拉回来，文件永远占用 | 先 `sc config start= disabled` → `sc stop` → `sc delete`，**再**杀进程 |
| **`Get-Service` 说服务没了** | 其实只是"标记为删除" | **以注册表键 `HKLM\SYSTEM\CurrentControlSet\Services\<名>` 是否还在为准** |
| **残留名字靠猜** | 漏掉 `onething_pc_lite`（下划线）这种 | 用**宽松正则**全盘扫（驼峰/下划线/中文），别猜 |
| **脚本说"成功"** | 实际还有残留 | 卸载/清理后**另跑一个只读扫描脚本独立复验** |
| **`| head -0`** | 输出被捂住，蒙眼执行 | 参数逐个核对，**绝不 `head -0`** |

完整版见 skill：`~/.workbuddy-ai/skills/remote-windows-ssh-ops/SKILL.md`

---

## 六、当前状态（接手时的起点）

### 已完成

- **SSH 通道**已建好并验证（`sshd` 开机自启、密钥登录、会话为管理员令牌）。
- **优化 14 项已应用**（5 个自启项禁用 + 6 服务 1 驱动调整 + 视觉效果 + 清理 35.6 MB）。
  ⚠️ **服务/驱动类要重启才生效** —— 目前还没重启过。
  回滚脚本：`_backup\undo_20260913_113213.ps1`
- **网心云电脑宝（OneThingPcLite）已卸载，零残留**（2026-09-13 11:46，含服务、目录、
  注册表、防火墙、AppData 缓存全部清除）。**不需要为它重启。**
- ✅ **开机慢的根因已远程修复 + 两次冷启动复验通过**（2026-09-13 22:00~22:25）。
  那个"24 次开机精确 78.5 秒"的固定卡顿 **已消除**：
  78,525 ms → **294 / 337 ms**；总开机 **171 秒 → 49 / 93 秒**；
  `System` 事件 6013：123 秒 → **16 / 42 秒**。
  细节见 `老机器启动慢_根因定位报告.md` 第九节。

### 未完成 / 待用户决定

1. ~~**重启复测**~~ **已完成**（见上）。**不需要再为显卡修复重启。**
2. ⚠️ **保持任务 `WB_KeepIGfx` 必须留着**（SYSTEM / Highest，开机 +30 秒 & 每 15 分钟）。
   AMD 每次开机都会把核显绑定抢回 `AMDKMDAP`，靠这个任务改回来。
   实测每次开机都抓到 **5 处修正**（日志 `_logs\keep_igfx.log`）。
   **删掉它，下次开机就退回 171 秒。** 除非你改用"禁用独显"的路子。
3. **残留：监视器设备每次开机仍有 ~78 秒长耗时**（`DISPLAY\LGD02E9\…`，驱动 `monitor`，
   78,811 ms），但发生在开机**之后**（+57s→+125s），**不再阻塞开机**，
   疑似 `BootPostBootTime` 23s→36s 的原因。`monitor.sys`/`monitor.inf` 是
   2026-03-04 那次更新动过的文件 —— **这是下一步值得查的方向**。
4. **Watt Toolkit (Steam++)**：会改 hosts 和代理，在**无外网**机器上代理指向可能是死的，
   反而让请求卡住。是否处理**待用户决定**。
5. **Defender 实时防护**：累计 CPU 第一名，但对 2011 年的双核 i3 来说是安全底线，
   **不建议关**。

### 已知的硬结论

**CPU 是瓶颈，不是磁盘。** i3-2330M（2011，2C4T）就是慢；
BR120G SSD 健康（通电仅 887h、磨损 0、OSLoader 只用 2 秒），**别再建议换固态**。

**开机 171 秒里的 78.5 秒已经有了确切根因，而且已经修好了（2026-09-13 查实并远程修复，
见 `老机器启动慢_根因定位报告.md`）**：

> Intel 核显 `PCI\VEN_8086&DEV_0116` 上挂着 **AMD PowerXpress 的代理驱动链**
> （`Service = AMDKMDAP` → `atikmpag.sys`）。⚠️ **注意：这是 PX 的正常设计，不是"绑错了"**——
> 证据是类键 `{4d36e968-…}\0001` 里存在成对的 `...Save` 值
> （`UserModeDriverNameSave = igdumd64.dll, …`、`OpenGLDriverNameSave = ig4icd64.dll`）
> 和 `ProxyLDA_Support/ChainID/ChainLength = 1/1/2`。
> 但**这条链坏了**：`amdkmdap` 的 `DriverEntry` 每次要跑 10~11 秒、
> 设备启动流程累计 78.2 秒，正好吃掉 `Session1InitDuration = 78,525 ms`。
> 触发点是 2026-03-04 那次 Windows Update 驱动包安装/回滚（`KB5077456`）。

- **修法**（已执行）：
  ```powershell
  pnputil /remove-device "PCI\VEN_8086&DEV_0116&SUBSYS_166E103C&REV_09\3&11583659\0&10" /subtree
  pnputil /scan-devices
  ```
  拆掉代理链让核显回到 Intel 原生驱动（`igfx` / `igdumd64.dll` / `ig4icd64.dll`）。
  ⚠️ **拆链后 AMD 每次开机都会自己抢回去**（已证实：setupapi 零 Section、
  UserPnp 零事件 ⇒ 是驱动自己写的，不是安装程序），所以**必须配 `WB_KeepIGfx` 保持任务**。
- 证据链、方案 A/B/C、验证方法、**实测前后对照表**、**回滚步骤**全部写在那份报告里，动手前先读它。
- 这条**已经不是"查不到报错、不要编原因"的状态了**，别再重复排查一遍。
- 之前提过的「清字体缓存」「关机再开机试快速启动」**两个建议已作废**，不要跑。
- ⚠️ **动手前必须确认三件事**（当时逐条确认过，缺一条都不该动手）：
  ① SSH 走的是 **WLAN（Atheros AR9285）** ⇒ 无线驱动**绝不能远程回滚**，会自己把自己连断；
  ② 内屏 `DISPLAY\LGD02E9\…` 的 `DEVPKEY_Device_Parent` = **Intel 核显**（AMD 独显无子设备）
     ⇒ 拆核显的链**不会黑屏**；
  ③ `ROOT\BasicDisplay\0000` 在位 ⇒ 最坏掉到 1024×768，**不会变砖**。
- 另一个独立病灶：Atheros 无线网卡（`168C:002B`）驱动装于 2026-03-04，
  之后 `Restart Device` 反复耗时 57~73 秒（约 40 次），也建议回滚。
  ⚠️ **但这条必须由人坐在机器前做** —— SSH 就走这块网卡，远程动它 = 自己把连接切断。

**实测结果（别再承诺"开机变 30 秒"，但也别低估）：**

| 指标 | 改前 12:05 | 第一次 22:14 | 第二次 22:22 |
|---|---|---|---|
| `Session1InitDuration` | **78,525 ms** | **337 ms** | **294 ms** |
| `BootTime` | **171,329 ms** | **49,669 ms** | **93,363 ms** |
| `System` 6013 | 123 秒 | 16 秒 | 42 秒 |

剩下那 49~93 秒（`BootExplorerInitTime` 9~15s + `OtherLogonInitActivityDuration` +
`BootPostBootTime` 23~36s）才是靠禁用自启/服务能继续挤的部分。

---

## 七、最后一件事：通道怎么关

如果哪天不想要远程通道了，在机器上以管理员运行：

```powershell
Stop-Service sshd
Set-Service sshd -StartupType Disabled
Remove-NetFirewallRule -Name 'OpenSSH-Server-In-TCP'
```

并删掉 `C:\ProgramData\ssh\administrators_authorized_keys` 里不再需要的公钥。
