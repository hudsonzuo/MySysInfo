# 1号进程配置  
  
路径：OS基础信息/init系统/1号进程/1号进程配置  
来源：实测 DIR:/etc/systemd/（15 个 .conf 逐文件读取）  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
> 原分区：本机实测：**全默认**
快照日期：2026-10-25
  
- /etc/systemd/ 全部 .conf（system/journald/logind/resolved/timesyncd/coredump/sleep/oomd/pstore/networkd/user.conf）**均为零有效行**（出厂注释态）  
- 结论：本机 systemd 行为 = 发行版默认 + unit 自身配置 + enable 选择，无管理员级调参  
- 改动姿势：原文件旁建同名 `.d/*.conf` 片段或直接编辑（systemd 吸收两者）  
  
## 配置家族与归属  
  
| 文件 | 管什么 | 深入处 |  
|---|---|---|  
| **system.conf** | **PID1 自身**（管理器环境/超时/日志级/默认限制） | 本节点 |  
| journald.conf | journal 大小/存储 | 运行态 → health-系统健康/日志与报错 |  
| logind.conf | 会话/电源/座位 | → bootup-系统启动/login阶段 |  
| resolved.conf / timesyncd.conf | DNS / NTP | → net-网络 |  
| networkd.conf | 网络守卫 | 在位**未用**（NetworkManager 主政）→ net-网络 |  
| coredump.conf | 核心转储 | → health-系统健康 |  
| sleep/oomd/pstore.conf | 睡眠/用户态 OOM/崩溃暂存 | — |  
| user.conf + user/ | 用户实例全局 | → bootup/login阶段（会话） |  
  
## 边界  
  
- 普通 unit 文件怎么写 → [服务接口/服务单元/](../../服务接口/服务单元/)；影响 unit 行为的手段 → [服务配置/](../../服务接口/服务配置/)  
