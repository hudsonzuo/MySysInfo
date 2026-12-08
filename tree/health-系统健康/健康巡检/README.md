# 健康巡检  
  
路径：health-系统健康/健康巡检  
定位：定期巡检的项清单与工具面盘点——"系统现在还好吗"的一次性/周期性体检（安全**防御本体** → safe-安全）  
来源：实测 TOOL:equery, systemctl；FILE:/proc/config.gz、/sys/kernel/security/lsm  
验证：2026-10-25  
  
## 巡检项清单（周检建议）  
  
| # | 项 | 手段 | 详见 |  
|---|---|---|---|  
| 1 | error 级日志 | `journalctl -p 3 --since -1w` | 日志与报错/ |  
| 2 | 磁盘水位 | `df -h`（水位以实测为准，告警线见 磁盘空间/） | 磁盘空间/ |  
| 3 | 资源走势 | free/uptime 采样 | 资源占用/ |  
| 4 | SMART | `smartctl -H /dev/sd{a,b}` | 存储维护/ |  
| 5 | 失败单元 | `systemctl --failed` | bootup/05-init阶段/unit编排 |  
| 6 | rootkit 定时查 | chkrootkit.timer 自动（见下） | safe-安全 |  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-25
再验证命令：equery list app-forensics/chkrootkit
再验证命令：equery list app-forensics/aide
再验证命令：systemctl list-timers chkrootkit.timer

| 工具 | 快照当时状态 |
|---|---|
| **chkrootkit 0.58b** | ✓ 已装；timer 活跃（下次触发以再验证为准） |
| **aide 0.18.8** | ✓ 已装且基线已建（/var/lib/aide/aide.db）→ safe-安全/防篡改 |
| lynis | ✗ 未装（综合体检，建议引入） |
| auditd | ✗ 未装（内核 AUDIT=y 编译在，用户态缺位） |
  
## 安全相关读数（防御本体 → safe-安全）  
  
- SELinux/AppArmor：编译未激活（LSM 列表无之 → OS-基础信息/内核/安全/访问控制）  
- IMA/EVM：在活动 LSM 栈，仅度量未配置策略  
- chkrootkit 历史报告：`journalctl -u chkrootkit.service`  
  
## 待改进项汇总（全树联动）  
  
1. 磁盘水位与 journal 占用核查（→ 磁盘空间/）  
2. lynis/auditd 缺位（aide/chkrootkit 已就位；引入建议 → safe-安全）  
3. aing ∈ root/disk/kmem 组过权（→ pam-授权管理/账户/组/）  
4. NTP 未同步（→ bootup/05-init阶段/用户态基础配置/）  
