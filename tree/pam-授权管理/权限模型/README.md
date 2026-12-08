# 权限模型  
  
路径：pam-授权管理/权限模型  
定位：与"登录授权"（PAM）互补——登录之后，**谁能对什么做什么**的运行时授权体系  
来源：实测 TOOL:getcap, ls, systemctl, sudo -l；DIR:/etc/polkit-1/rules.d  
验证：2026-10-25  
  
## 层次（由粗到细）  
  
| 层 | 机制 | 详见 |  
|---|---|---|  
| 基础 | DAC：rwx × owner/group/other + 特殊位 | [DAC/](DAC/) |  
| 扩展 | POSIX ACL（按用户/组细化） | [ACL/](ACL/) |  
| 细粒度 | capabilities（拆分 root 能力） | [capabilities/](capabilities/) |  
| 规则化 | sudo（命令级提权规则） | [sudo/](sudo/) |  
| 图形层 | polkit（动作级授权代理） | [polkit/](polkit/) |  
| 强制 | MAC：SELinux/AppArmor（**本机均未启用**） | [MAC/](MAC/) |  
  
## 历史实测（快照，勿作现状）
> 原分区：本机基线（实测）
快照日期：2026-10-25
  
- setuid 提权点：/usr/bin/sudo、/usr/bin/passwd = `-rwsr-xr-x root`（常规形态）  
- 良好实践样本：/usr/bin/ping **非 setuid**，仅 `cap_net_admin,cap_net_raw=p`  
- polkit active；/etc/polkit-1/rules.d/ **空**（纯默认规则）  
- MAC 未启用（LSM 活动清单 → OS-基础信息/内核/安全）  
  
## 判定示例  
  
- "为什么我能/不能运行 X" → DAC/ + capabilities/ + sudo/  
- "U盘拷贝要密码" → polkit/（udisks2 action）  
- "sudo 为什么不问密码/问谁的密码" → sudo/  
