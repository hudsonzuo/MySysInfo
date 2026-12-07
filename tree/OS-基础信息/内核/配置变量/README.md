# 配置变量  
  
路径：OS基础信息/内核/配置变量  
来源：实测 TOOL:sysctl, DIR:/proc/sys  
验证：2026-10-24  
  
## 机制（静态知识）  
  
- 运行时参数树 DIR:/proc/sys，TOOL:sysctl 读写  
- **持久化**：sysctl.d 目录（/etc 优先于 /run、/usr/lib）；本机 /etc/sysctl.d 不存在 → 仅包自带 /usr/lib/sysctl.d（60-gentoo.conf: kernel.sysrq=1）  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测快照（2026-10-24）
快照日期：2026-10-24
  
| 变量 | 值 | 来源与备注 |  
|---|---|---|  
| vm.swappiness | **10** | ⚠ **未持久化**（sysctl.d 无记录）→ 重启回默认 60 |  
| kernel.dmesg_restrict | 1 | 编译默认（CONFIG_SECURITY_DMESG_RESTRICT=y） |  
| kernel.kptr_restrict | 0 | 默认（可加固，见 安全/攻击面削减） |  
| kernel.unprivileged_bpf_disabled | 2 | 不可逆禁用非特权 eBPF |  
| kernel.randomize_va_space | 2 | 全 ASLR |  
| kernel.yama.ptrace_scope | 1 | Yama 启用 |  
| vm.dirty_ratio / vfs_cache_pressure | 40 / 100 | 默认 |  
  
## 工具  
  
TOOL:`sysctl -a`、`sysctl -w`（临时）、写 /etc/sysctl.d/*.conf + `systemd-sysctl`（持久）  
