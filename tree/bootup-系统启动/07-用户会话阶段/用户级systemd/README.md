# 用户级 systemd  
  
路径：bootup-系统启动/07-用户会话阶段/用户级systemd  
定位：systemd --user 实例——用户单元、环境注入、lingering（系统级 unit 编排 → 05-init阶段/unit编排）  
来源：实测 TOOL:systemctl --user, loginctl；DIR:~/.config/systemd/user  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 用户级 enabled 仅 3 项：`pipewire-pulse.service`、`pipewire-pulse.socket`、`wireplumber.service`  
- pipewire 本体进程在跑但未 enable——由 socket/依赖链拉起（音频栈全貌 → 音频栈/）  
- `Linger=no`（loginctl show-user aing）：**登出即停**用户实例，无免登录常驻服务  
  
## 通用知识  
  
- **实例生命周期**：首次登录由 user@.service 拉起（PAM session 环节触发），随末位会话退出而停（除非 linger）  
- **unit 目录优先级**：~/.config/systemd/user > /etc/systemd/user > /usr/lib/systemd/user  
- **环境注入**：environment.d、`~/.config/systemd/user.conf.d/`、登录时 import（XDG 变量链见 06-login阶段）  
- **与 XDG autostart 的桥**：systemd-xdg-autostart-generator 把 autostart .desktop 转成用户单元（target: xdg-desktop-autostart.target）  
- **linger**：`loginctl enable-linger` 免登录常驻（本机未开——开机会更快进服务态，但登出后进程残留）  
  
## 调查方法  
  
- `systemctl --user list-units / list-unit-files / status <unit>`  
- 日志：`journalctl --user -u <unit>`；环境核对：`systemctl --user show-environment`  
  
## 交叉  
  
- 音频用户服务 → 音频栈/；lingering 与会话生命周期 → 06-login阶段/会话管理；系统级对应面 → 05-init阶段/unit编排  
