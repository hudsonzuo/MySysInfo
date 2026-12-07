# 内置功能  
  
路径：OS基础信息/内核/内置功能  
来源：实测 FILE:/proc/config.gz（=y 共 3041 项）  
验证：2026-10-24  
  
编译进内核（=y）的功能面，回答"内核是否支持X"。  
模块形态（=m）的清单见 ../内核模块/；安全类见 ../安全/。  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测（=y 功能清单）
快照日期：2026-10-24
  
### 调度与平台  
  
- SMP、PREEMPT_DYNAMIC、HZ_300、CPU_FREQ（默认 governor=schedutil）  
- ACPI 核心、**SUSPEND=y、HIBERNATION=y**（挂起+休眠到盘均可用）  
- EFI：EFI_STUB=y、EFIVAR_FS=y（efivars 可挂载）  
- KVM_GUEST=y（可作虚拟机客户机运行）  
  
### 内存  
  
- SLUB 分配器、MEMCG（cgroup 内存记账）、ZSWAP=y（lzo）、KSM=y、TRANSPARENT_HUGEPAGE=madvise  
  
### 文件系统（=y）  
  
| 用途 | 项 |  
|---|---|  
| 本机磁盘 | **ext4**、**xfs**、**btrfs**（均含 POSIX_ACL/Security、64bit、quota） |  
| 伪文件系统 | proc、sysfs、tmpfs、devtmpfs、configfs、efivarfs、cgroup/fs |  
  
### 网络协议栈  
  
- INET=y、**IPV6=y**、IP_MULTIPLE_TABLES（策略路由）  
- netfilter 框架 =y，规则引擎 nf_tables 全家 =m（见 内核模块）  
  
### 命名空间/容器  
  
- NAMESPACES 全集（USER/PID/NET/UTS/IPC/CGROUP_NS）、CGROUPS=y（v1+v2，MEMCG_V1 兼容）  
  
### 可观测与调试  
  
- **PERF_EVENTS=y、FTRACE=y**、BPF_SYSCALL=y + BPF_JIT_ALWAYS_ON=y  
- IKCONFIG=y（config.gz 自省）、KPROBES 体系  
- **AUDIT=y + AUDITSYSCALL=y**：内核审计在（用户态 auditd 未装——修正 health/安全状况 的"audit 不可用"表述：是工具未装，非内核缺）  
  
### 加密与安全（详见 ../安全/）  
  
- CRYPTO 基座 =y（197 项算法）；seccomp/landlock/yama/lockdown/IMA/EVM 框架 =y  
  
## 判定示例  
  
- "支持btrfs吗" → 本节点（=y，直接可用）  
- "支持NTFS吗" → =m，见 ../内核模块/（自动加载）+ 06（ntfs3g）  
- "能休眠吗" → 本节点（HIBERNATION=y；swap 8G ≥ 内存16G 的一半，休眠需 swap ≥ 内存，**不满足**）

## 调查方法

- `zcat /proc/config.gz | grep -i <fs名>`
- `cat /proc/filesystems`
