# 图形登录  
  
路径：bootup-系统启动/06-login阶段/图形登录  
定位：本机主登录链路——sddm 拉起图形栈、跑 greeter、代用户启动桌面会话（认证 PAM 细节 → pam-授权管理）  
来源：实测 DIR:/etc/sddm.conf.d, /usr/share/wayland-sessions, /usr/share/xsessions；TOOL:systemctl, loginctl, env  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- sddm.service enabled + active；**无 /etc/sddm.conf 主文件**，仅 `/etc/sddm.conf.d/01gentoo.conf`（只含 `[General]` + `InputMethod=` 空项）→ 其余全默认  
- 可选会话源：  
  - `/usr/share/wayland-sessions/plasma.desktop`（Wayland）  
  - `/usr/share/xsessions/plasmax11.desktop`、`Xsession.desktop`（X11）  
- **快照当时选定 plasmax11 → X11 会话**：`XDG_SESSION_TYPE=x11`、`DISPLAY=:0`、无 `WAYLAND_DISPLAY`（注：登录界面上 Wayland/X11 由用户选择，两次开机可以不同——快照仅记录当时选择）  
  
## 通用知识  
  
- **DM 职责链**：起图形栈（本机 X11 via sddm-helper；Wayland 则直接 KMS）→ greeter（登录界面）→ 校验 PAM → 代用户 exec 会话 desktop 文件的 Exec=  
- **sddm 配置查找序**：`/usr/lib/sddm/sddm.conf.d/` → `/etc/sddm.conf.d/*.conf` → `/etc/sddm.conf`（逐层覆盖）；`sddm --example-config` 出全量模板  
- **autologin**：[Autologin] 节 + `sddm-autologin` PAM 栈（免密，安全代价）  
- **Wayland vs X11**：greeter 与会话可异构；Wayland 会话 `Type=wayland`（loginctl 可见）  
  
## 调查方法  
  
- `systemctl status sddm`；`journalctl -b -u sddm`（greeter/会话启动日志）  
- 当前会话类型：`loginctl show-session <id> -p Type` / `echo $XDG_SESSION_TYPE $DISPLAY $WAYLAND_DISPLAY`  
- greeter 试跑：`sddm-greeter --test-mode --theme <主题目录>`  
  
## 子节点规划（待建）  
  
- sddm配置/ — 主题、greeter、autologin  
- 会话类型/ — Wayland/X11 选择与差异  
  
## 交叉  
  
- PAM 栈 → pam-授权管理；图形栈就绪前提 → 03-内核阶段/硬件驱起（DRM）；会话后续 → 07-用户会话阶段  
