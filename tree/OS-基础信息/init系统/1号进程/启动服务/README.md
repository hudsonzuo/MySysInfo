# 启动服务（systemd 启动逻辑原理）  
  
路径：OS基础信息/init系统/1号进程/启动服务  
来源：实测 FILE:/usr/lib/systemd/system/*.target（Requires/Wants/After 指令实测）；通用知识  
验证：2026-10-25  
  
只讲**机制原理**；某次启动的实际编排/耗时/失败服务 → bootup-系统启动/init阶段  
  
## 拉起：依赖事务  
  
- 三类指令：  
  - 依赖：Wants=（尽力拉起）/ Requires=（失败则连带退）/ Requisite=（不拉只查）/ BindsTo=/PartOf=（生命周期绑定）  
  - 排序：After=/Before=（仅定序，不产生依赖）  
  - 条件：Condition*/Assert*（不满足则跳过/失败，如 ConditionPathExists）  
- systemd 收敛为**依赖事务图**，原子提交：缺依赖自动补齐、循环拒绝、失败连带标记  
- 并行度只受排序约束（对比 sysv 串行编号启动）  
  
## 激活模式  
  
| 模式 | 机制 | 本机实例 |  
|---|---|---|  
| 常驻 | target 聚合直接拉起 | sysinit 期 journald/udevd（见 [基础服务/](../../基础服务/)） |  
| 按需 | socket/dbus/path 触发 | sockets.target 全家（journald×3、logind-varlink…） |  
| 定时 | timer | tmpfiles-clean.timer |  
  
## 历史实测（快照，勿作现状）
> 原分区：本机 target 拉起链（实测指令）
快照日期：2026-10-25
  
```  
default.target→graphical.target（Requires=multi-user，Wants=display-manager）  
  └─ multi-user.target ──┬─ getty.target（WantedBy getty@tty1）  
     └─ basic.target（Requires=sysinit；Wants=sockets/timers/paths/slices）  
         └─ sysinit.target（Wants=local-fs/swap）→ journald/udevd/tmpfiles…  
```  
  
- display-manager 由 graphical **Wants=** 拉起（非 enabled 独有）；管理员 enable 只是向 target 加符号链接（→ 服务接口/服务配置）  
