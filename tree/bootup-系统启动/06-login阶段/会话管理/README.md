# 会话管理  
  
路径：bootup-系统启动/06-login阶段/会话管理  
定位：logind——两条登录链路共用的收口：会话/座位追踪、设备访问 ACL、电源动作授权  
来源：实测 TOOL:loginctl；FILE:/etc/systemd/logind.conf  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 当前会话（loginctl show-session 5）：  
  
| 字段 | 值 |  
|---|---|  
| Id / Name | 5 / aing |  
| Seat / TTY | seat0 / tty2 |  
| Type / Desktop | **x11** / KDE |  
| Class / State / Active | user / active / yes |  
| Remote | no |  
  
- /etc/systemd/logind.conf **全默认**（仅 `[Login]` 空节，无自定义项）  
  
## 通用知识  
  
- **logind 职责**：会话生命周期（CreateSession/CloseSession D-Bus）、seat（seat0=本机全部输入输出设备）、**设备 ACL**（登录瞬间把 /dev/dri、input 等授权给该用户，登出回收）、电源动作（poweroff/reboot/suspend 经 polkit 授权）、空闲检测（IdleHint）  
- **会话 Class**：user（真会话）/ greeter（登录界面）/ manager（未落地的管理会话）；同用户多会话时 **Active 只有一个**（获得键盘焦点的那个）  
- **linger**：`loginctl enable-linger <user>` 使用户实例免登录常驻（配合 07-用户会话/用户级systemd）  
- KillUserProcesses=（默认 no）：登出是否杀用户进程  
  
## 调查方法  
  
- `loginctl list-sessions` / `show-session <id>` / `seat-status seat0`  
- 电源授权链排查：`busctl call org.freedesktop.login1 … CanPowerOff` + polkit 规则  
- 会话内变量：`loginctl show-session $XDG_SESSION_ID`  
  
## 交叉  
  
- 电源/空闲运维策略 → health-系统健康；用户实例与会话子系统 → 07-用户会话阶段；PAM → pam-授权管理  
