# kernel_env（内核 → PID1 的环境传递）  
  
路径：OS基础信息/init系统/1号进程/kernel_env  
来源：实测 FILE:/proc/1/environ（**root-only，值待 root_probe**）；通用知识  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- /proc/1/environ 读取 EPERM（普通用户）——PID1 环境明细需 root 补测  
  
## 机制（通用）  
  
- **内核本身不给 PID1 传环境**：execve 启动 init 时 envp 基本为空（对比 argv 承接 cmdline 尾部，见 [kernel_parameters/](../kernel_parameters/)）  
- 环境的实际来源：initramfs 阶段残留（switch_root 后大部分清空）+ 显式注入  
- PID1 argv 中的 `--deserialize=52`：前任（initramfs 期）管理器状态经 fd 序列化传递——switch_root 交棒痕迹，非内核环境（解剖 → [initramfs/用户端/](../../../initramfs/用户端/)）  
  
## PID1 环境与服务环境的分层（易混点）  
  
| 层 | 载体 |  
|---|---|  
| PID1 管理器环境 | /etc/systemd/system.conf 的 DefaultEnvironment=（本机默认） |  
| 环境生成器 | /usr/lib/systemd/system-environment-generators/*（如 30-systemd-environment-d-generator，读 /etc/environment 等） |  
| 服务进程环境 | unit 内 Environment=/EnvironmentFile=、environment.d(5)（用户实例） |  
  
- 判定"服务为何看不到某变量"：先分层再排查（服务环境面 → [服务接口/服务配置/](../../服务接口/服务配置/)）  
