# login 阶段  
  
路径：bootup-系统启动/06-login阶段  
定位：init 就绪后取得交互入口——图形/字符两条链路，认证经 PAM，会话归 logind 管理  
来源：实测 TOOL:loginctl, systemctl；FILE:/etc/login.defs, /etc/pam.d/  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 图形链路（本机实际路径）：graphical.target → **sddm.service**（active）→ sddm 打开 tty、初始化、触发图形登录 → PAM(/etc/pam.d/sddm) → Plasma 会话（**本次 X11**：plasmax11，Type=x11，DISPLAY=:0；Wayland 可选，见 图形登录/）  
- 字符链路（备用）：agetty 启用 tty（getty@tty1 运行中）→ login → PAM(/etc/pam.d/login)，均读 FILE:/etc/login.defs  
- 会话管理：systemd-logind；loginctl 实测当前会话：`5  aing  seat0  tty2  x11  active`，另有 manager 会话  
- PAM 触发点：本机 /etc/pam.d/ 下实测 40 项（login、sddm、sddm-autologin、sddm-greeter、kde、su、sudo、sshd、system-auth、system-login…），详见 pam-授权管理  
  
## 通用知识  
  
- **getty 族**：agetty（util-linux）、mingetty；systemd 用 **logind + agetty 按需实例化**（tty.socket 激活）  
- **显示管理器**（DM）：sddm/GDM/lightdm——起图形栈（Wayland/X）、跑 greeter、代用户跑 session  
- **logind**：会话/座位（seat0）生命周期、电源动作 polkit 授权、tty/设备访问 ACL  
- autologin 链：sddm-autologin PAM 模块（免密但有安全代价）  
  
## 调查方法  
  
- `loginctl list-sessions` / `loginctl show-session <id>`；`systemctl status sddm`  
- `systemctl get-default`（graphical vs multi-user 决定有无 DM）  
- PAM 栈：`grep -r . /etc/pam.d/<service>`；调试 `pamtester`  
  
## 子节点  
  
- [图形登录/](图形登录/) — sddm、greeter、Wayland/X11 会话选择（本机主链路）  
- [字符登录/](字符登录/) — agetty、login.defs、shell 初始化链（备用链路）  
- [会话管理/](会话管理/) — logind、seat、设备 ACL、polkit 电源（两链路共用收口）  
  
## 交叉  
  
- PAM/账户体系 → pam-授权管理；sddm 开机自启属 05-init阶段/unit编排  
- 上一阶段 → 05-init阶段；下一阶段 → 07-用户会话阶段  
