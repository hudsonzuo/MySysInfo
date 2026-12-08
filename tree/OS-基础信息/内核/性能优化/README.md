# 性能优化  
  
路径：OS基础信息/内核/性能优化  
来源：实测 TOOL:sysctl, DIR:/sys/devices/system/cpu, DIR:/sys/block  
验证：2026-10-24  
  
本机已做的与可做的性能调优。  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测（已生效）
快照日期：2026-10-24
  
| 项 | 值 | 状态 |  
|---|---|---|  
| CPU governor | **performance**（默认应为 schedutil） | ⚠ **未持久化**（cpupower 服务 inactive、无 /etc/conf.d/cpupower；可能来自桌面 power-profiles） |  
| EPP | performance | 同上 |  
| vm.swappiness | 10 | ⚠ 未持久化（见 配置变量） |  
| IO 调度器 sda | mq-deadline（可选 none/kyber/bfq） | SSD 默认 |  
| 抢占 | PREEMPT_DYNAMIC（full） | 编译默认 |  
| ZSWAP | 开（lzo） | 编译默认 |  
| THP | madvise | 编译默认 |  
| 编译优化 | -march=native -O2（用户态，见 OS/包管理） | make.conf |  
  
## 建议（待办）  
  
1. swappiness/governor 若需保留 → 写 /etc/sysctl.d/ + 启用 cpupower.service  
2. NVMe 场景可试 none 调度器；HDD sdb 建议 mq-deadline/bfq  
  
## 工具  
  
TOOL:`cpupower frequency-info`、`turbostat`、`perf`、`sysstat` 系（pidstat/iostat → health/资源占用）  
