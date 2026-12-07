# 字符登录  
  
路径：bootup-系统启动/06-login阶段/字符登录  
定位：备用登录链路——agetty→login→PAM→shell（无图形栈依赖，图形故障时的救生通道）  
来源：实测 TOOL:systemctl；FILE:/etc/login.defs, /etc/profile, DIR:/etc/profile.d  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- **getty@tty1.service 运行中**（tty1，Ctrl+Alt+F1 可达；tty2 被 sddm 图形会话占用）  
- login.defs 关键项（grep 实测）：`FAIL_DELAY=3`（失败延时 3s）、`LOGIN_TIMEOUT=60`、`ENV_PATH/ENV_SUPATH`（基础 PATH）  
- /etc/profile.d/ 实测：00-prompt-command.sh、70-systemd-shell-extra.sh、80-systemd-osc-context.sh、flatpak、gawk、debuginfod…（shell 环境注入源）  
  
## 通用知识  
  
- **systemd 化的 getty**：`getty@.service` 模板按需实例化（getty.target 汇聚；tty.socket 可热激活新终端）；/login.defs 只管 login(1)，PAM 管认证，职责分离  
- **shell 初始化链**（login shell）：`/etc/profile` → `/etc/profile.d/*.sh` → `~/.bash_profile`；非 login 交互 shell 只读 `~/.bashrc`（此差异是环境变量丢失的常见原因）  
- /etc/securetty 已被现代 PAM 忽略（历史遗物）  
  
## 调查方法  
  
- `systemctl status getty@tty1`；`chvt 1`（切终端）；`journalctl -b -t login`（登录成败审计）  
- shell 启动追踪：`bash -lx`；PATH 排查 `echo $PATH` 对照 ENV_PATH  
  
## 交叉  
  
- PAM/账户体系 → pam-授权管理；桌面会话的环境注入对比 → 07-用户会话阶段；tty2 被图形占用 → 本阶段/图形登录  
