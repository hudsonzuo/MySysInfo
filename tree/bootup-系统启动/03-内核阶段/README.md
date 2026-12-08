# 内核阶段  
  
路径：bootup-系统启动/03-内核阶段  
定位：内核被装入内存后：解压、体系结构初始化、核心子系统建立、硬件驱起——直到把 0 号进程交给 initramfs 的 /init  
来源：实测 TOOL:dmesg, journalctl -b -k；FILE:/proc/cmdline, /proc/version  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 内核：6.18.38-gentoo-dist（EFI_STUB=y、PREEMPT_DYNAMIC、HZ_300，详见 OS-基础信息/内核）  
- 本机由 systemd-boot 经 UKI 装载（非内核 EFISTUB 自链）  
- cmdline：`quiet splash systemd.machine_id=…`（quiet 抑制早期内核消息，排查时可临时去掉）  
- 2026-10-24 实测：内核 17:41:15 起跑 → 17:41:20 sddm 运行（用户空间约 5s 内就绪，其中内核段见 `systemd-analyze`）  
  
## 通用知识  
  
- **流程概览**（start_kernel 主线）：解压/重定位 → 体系结构初始化（页表/内存管理）→ SMP 唤醒次 CPU → 中断/时钟/调度器 → VFS/rootfs 准备 → 挂载 initramfs 为根 → 执行 /init（交棒 04）  
- **cmdline 关键参数**：root=（真根）、init=（1 号进程）、rootflags=、quiet/debug、loglevel=  
- **消息通道**：printk ring buffer → dmesg/journalctl -b -k；时间戳从 0.000000（内核起跑）计  
- 内核 panic 常见于此段：root= 错、initramfs 缺驱动、console= 配错  
  
## 子节点（按子系统建立时序）  
  
- [内存管理/](内存管理/) — memblock→buddy→slab 建立时间线 + 运行态内存读数  
- [进程管理/](进程管理/) — 0/1/2 号进程骨架、调度类、cgroup  
- [硬件驱起/](硬件驱起/) — 总线枚举、驱动绑定（probe）、/sys 设备树、模块加载  
- [安全管理/](安全管理/) — KASLR/LSM/lockdown/签名强制的激活时序与运行态验证  
  
## 调查方法  
  
- `journalctl -b -k` / `dmesg -T`（内核时间线，早期为相对秒）  
- `systemd-analyze`（firmware/loader/kernel 分段耗时）  
- `/proc/cmdline`、`cat /proc/version`  
  
## 交叉  
  
- 内核编译配置/内置功能/启动参数（静态）→ OS-基础信息/内核（含 内核启动/）  
- 下一阶段 → 04-initramfs阶段（UKI 内嵌，exec /init）  
