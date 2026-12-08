# 内存管理  
  
路径：bootup-系统启动/03-内核阶段/内存管理  
定位：内核期内存子系统的建立（memblock→buddy→slab）+ 运行态内存读数（静态配置 → OS-基础信息/内核）  
来源：实测 TOOL:free；FILE:/proc/meminfo, /proc/swaps；DIR:/sys/module/zswap/parameters  
验证：2026-10-25（框架节点，待逐级充实）  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
| 项 | 值 |  
|---|---|  
| MemTotal | 16174708 kB（物理 ~15.4Gi） |  
| 当前用量 | 已用 4.2Gi / 可用 11Gi / 缓冲缓存 6.2Gi（free -h） |  
| swap | /dev/sda2 分区 8Gi，**0B 已用** |  
| zswap（运行态） | **enabled = N**（/sys/module/zswap/parameters/enabled）⚠ 与 OS/内核/性能优化 记录"ZSWAP 开（lzo）"不一致，待核对（编译内含 ≠ 运行启用） |  
  
## 通用知识  
  
- **启动时间线**：固件上报内存图 → 内核 **memblock**（早期临时分配器）→ memmap/page 结构初始化 → **buddy**（页分配器接管）→ **slab/slub**（对象缓存）→ swap/zswap 初始化（initrd 后期）  
- **运行态机制**：page cache 回收、匿名页换出（swap）、THP 透明大页（本机 madvise）、OOM killer（oom_score）  
- **层级关系**：MemTotal = MemFree + used + buffers/cache（available 才是真实可用）  
  
## 调查方法  
  
- `free -h`、`/proc/meminfo`（总览）；`/proc/buddyinfo`（碎片度）；`/proc/vmstat`（事件计数）  
- `slabtop`（内核对象缓存）；进程级：`/proc/<pid>/smaps_rollup`  
- swappiness/THP 等调优参数（静态）→ OS/内核/配置变量、性能优化  
  
## 交叉  
  
- 编译配置（CONFIG_ZSWAP/THP）→ OS/内核/内置功能；调优 → OS/内核/性能优化  
- 持续内存监控/告警 → health-系统健康  
