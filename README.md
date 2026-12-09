# windows-desktop-ops

Windows 桌面与运维工具：主机监控、系统调优、剪贴板跨机同步、SSH 部署、媒体库与家庭看板。

| 项目 | 说明 | 版本 | 分支 |
|---|---|---|---|
| [桌面监控 deskmon](projects/deskmon) | CPU/GPU/温度采集与 TUI 面板，含笔记本远程巡检 | `v1` | — |
| [Windows 调优脚本集](projects/win10-tune) | SSH 服务部署、共享修复、系统优化、镜像切换，全部 PowerShell | `v1` | — |
| [跨机剪贴板同步](projects/clip-bridge) | 本机 ↔ 笔记本双向剪贴板：SSH 反向代理 + TCP 帧协议 + 后台常驻 | `v1` | — |
| [SSH 一键部署](projects/ssh-setup) | OpenSSH Server 安装与密钥配置脚本、笔记本截屏命令 | `v1` | — |
| [双机协同控制台](projects/duo-hub) | 桌面端 agent + Web 控制台，跨机文件与命令转发 | `v1` | — |
| [家庭媒体库与隧道](projects/nas-media) | 本地媒体服务器、字幕处理、内网穿透启动脚本 | `v1` | — |
| [MCP 工具服务](projects/ds-tools-mcp) | 零依赖 MCP server 与 CLI 客户端，供本地模型调用系统能力 | `v1` | — |
| [灵宝喊话器](projects/lingbao-shouter) | 麦克风混音与喊话工具，含设备切换与开机启动 | `v1` | — |
| [AutoClaw 自动续跑](projects/autoclaw-continue) | 识别界面忙碌状态并自动继续，含阈值标定与自检 | `v1` | — |
| [家庭看板](projects/family-board) | 局域网共享的看板页，含部署脚本与开机自启 | `v1` | — |
| [API 号池面板](projects/api-keypool) | 多 key 轮询与用量展示的前端面板 | `v1` | — |

文本文件 473 个，图片 53 张。

> 密钥、Cookie 与会话令牌在入库前已剔除或替换为 `<REDACTED>`。
