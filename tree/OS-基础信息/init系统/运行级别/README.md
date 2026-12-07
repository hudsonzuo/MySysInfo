# 运行级别（target 层级）  
  
路径：OS基础信息/init系统/运行级别  
来源：实测 TOOL:systemctl get-default, FILE:/etc/systemd/system/default.target, FILE:/usr/lib/systemd/system/*.target  
验证：2026-10-25  
  
systemd 无传统"运行级"，以 **target**（聚合型 unit）承接该语义。  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- default.target → **graphical.target**（全默认进图形）  
- 挂点：sddm 挂 multi-user.target.wants；getty@tty1 挂 getty.target  
  
## 历史实测（快照，勿作现状）
> 原分区：拉起链（指令实测）
快照日期：2026-10-25
  
```  
graphical.target（Requires=multi-user；Wants=display-manager）  
 └─ multi-user.target（网络/多用户就绪）  
     └─ basic.target（Requires=sysinit；Wants=sockets/timers/paths/slices）  
         └─ sysinit.target（Wants=local-fs/swap → 基础服务全家）  
```  
  
## sysv runlevel 对照  
  
| runlevel | target |  
|---|---|  
| 0 / 6 | poweroff / reboot |  
| 1 (s) | rescue |  
| 3 | multi-user |  
| 5 | graphical |  
  
## 操作  
  
- 查/改默认：`systemctl get-default` / `set-default`  
- 切换：`systemctl isolate <target>`（慎用）；救援：isolate rescue.target / emergency.target  
- 判定"运行级"问题先看 default.target 与挂点，不沿用 sysv 术语  
