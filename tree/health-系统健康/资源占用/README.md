# 资源占用  
  
路径：health-系统健康/资源占用  
定位：四维资源读数与热点定位（机制本体：内存 → bootup/03-内核阶段/内存管理、进程 → 进程管理）  
来源：实测 TOOL:free, ps, uptime, vmstat, ss, iostat, pidstat, slabtop
验证：2026-10-25  
  
## 工具矩阵  
  
| 维度 | 工具 |  
|---|---|  
| 进程 | `ps aux --sort=-%cpu` / `--sort=-%mem`；pidstat |  
| 进程总数 | `ps -e --no-headers | wc -l`（-e=全系统进程，裸 ps 只见本终端） |  
| CPU/IO/负载 | iostat、pidstat、`uptime`（load average） |  
| 内存 | `free -h`、vmstat |  
| 网络 | ss / netstat（端口视角 → net-网络/端口与负载） |  

```
ps -e --no-headers | wc -l
ps aux --sort=-%cpu | head -n 5
uptime
```
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测（2026-10-25 采样）
快照日期：2026-10-25
  
- 内存：15G 总量，已用 4.9G，可用 10G；**swap 8G 用量 0**  
- 热点：opencode（1.5%cpu/6.0%mem）、Firefox——桌面+开发用途，无常驻高耗服务  
- load：瞬时 1.04（1min）回落 0.28/0.09——正常抖动  
  
## 判读基准（通用知识）  
  
- load vs 逻辑核数（本机 16）：持续 > 核数的一半才值得关注  
- 内存看 **available**（10G）不看 free（缓存可回收）；swap 持续非零才需查  
- "卡"的分诊：load 高→CPU/IO；load 低但卡→等锁/图形栈（→ bootup/07-用户会话阶段）  
  
## 判定示例  
  
- "机器怎么这么慢" → 本节点四维采样定位热点进程  
- "内存够用吗" → available + swap 走势  
