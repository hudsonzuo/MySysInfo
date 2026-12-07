# KernelPanic  
  
路径：health-系统健康/KernelPanic  
定位：内核级崩溃的机制与应对（用户态崩溃走 coredump → 日志与报错/）  
来源：实测 FILE:/proc/sys/kernel/{panic,panic_on_oops,sysrq}；TOOL:journalctl --list-boots, coredumpctl  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-26
  
| 项 | 值 | 含义 |  
|---|---|---|  
| kernel.panic | **0** | panic 后**不自动重启**，停在现场（改 N = N 秒后重启） |  
| kernel.panic_on_oops | 0 | oops 不升级为 panic（容错继续跑） |  
| kernel.sysrq | **1** | 全开——panic 现场可用 Alt+SysRq 手工 sync/unmount/reboot |  
| kdump/kexec | ✗ kexec-tools 未装 | **无崩溃转储能力**（crashkernel 保留内存也未划） |  
| panic 史 | 无（--list-boots 连续正常） | 用户态崩溃 3 例（drkonqi SIGABRT，非内核） |  
  
## 通用知识  
  
- **panic 流程**：oops/致命错 → 打印调用栈与寄存器 → 停调度 → 按 panic= 决定挂住或重启  
- **常见诱因**：驱动缺陷（外部模块尤甚）、内存故障（→ 存储维护/ 内存侧）、硬件超频、文件系统损坏  
- **现场保全三件套**：  
  1. 拍照/抄录屏幕栈顶（panic 不落盘！）  
  2. 重启前 Alt+SysRq：`s`（sync）→ `u`（remount-ro）→ `b`（reboot）  
  3. 事后查 `/sys/fs/pstore`（ramoops 若有）与上次 boot 末尾 `journalctl -b -1 -e`  
- **深查路线**：装 kexec-tools + crashkernel= 预留 → kdump 抓 vmcore → crash 工具分析（本机未部署，属"重装级"投入）  
  
## 判定示例  
  
- "机器死机黑屏重启了" → 先分诊：panic（本节点）/ 用户态崩溃（coredumpctl）/ 断电硬件  
- 反复 panic 且诱因不明 → memtest（floor/硬件/内存）+ 近期新装模块回退  
  
## 交叉  
  
- panic 高发段（内核驱起）→ bootup-系统启动/03-内核阶段；日志侧 → 日志与报错/  
