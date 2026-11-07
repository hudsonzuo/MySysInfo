# 服务配置（影响服务单元工作的手段）  
  
路径：OS基础信息/init系统/服务接口/服务配置  
来源：实测 DIR:/etc/systemd/system/（wants 目录、alias）；通用知识  
验证：2026-10-25  
  
unit 写好之后的**影响面**：怎么启用、怎么覆盖、怎么注入环境与资源约束。  
  
## enable / alias / preset（启用层）  
  
- enable = 在 `*.wants/`、`*.requires/` 建符号链接（不改 unit）；alias = /etc/systemd/system/ 下直链  
- 本机实测：  
  - `display-manager.service` → /usr/lib/systemd/system/**sddm.service**（Alias 样本）  
  - default.target.wants/**ollama.service**、basic.target.wants/**nftables-load.service**（自建，→ safe-安全）  
  - getty@tty1、network-online/shutdown/timers.target.wants 等  
- preset 决定包安装 unit 的默认 enable 态（本机 sddm preset:disabled，属显式 enable）  
- mask：/etc/systemd/system/ 下指 /dev/null 的符号链接 = 彻底禁启  
- 判定"哪些服务开机自启"：`ls /etc/systemd/system/*.wants/`  
  
## drop-in 覆盖（改写层）  
  
- `<unit>.d/*.conf` 只追加/覆盖指令不动原 unit（包升级安全）；`systemctl edit <unit>` 生成  
- 与拷贝整个 unit 到 /etc 相比：drop-in 跟随上游升级，拷贝则永久分叉  
  
## 环境与资源（运行面）  
  
- 环境：unit 内 Environment=/EnvironmentFile=、PID1 DefaultEnvironment=、用户侧 environment.d(5)（分层辨析 → [1号进程/kernel_env/](../../1号进程/kernel_env/)）  
- 资源：slice/cgroup 归属，`systemctl set-property`（CPU/内存上限），静态落 /etc/systemd/system.control/ 或 unit drop-in  
- 运行态操作（start/stop/restart 及本次状态）属动态面 → bootup-系统启动/init阶段  
