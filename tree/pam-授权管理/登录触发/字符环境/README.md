# 字符环境触发  
  
路径：pam-授权管理/登录触发/字符环境  
定位：agetty→login 的字符终端认证链（流程时序 → bootup-系统启动/06-login阶段/字符登录）  
来源：实测 FILE:/etc/pam.d/login, /etc/login.defs；TOOL:systemctl  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- pam.d/login 存在（引用 system-login 族），由 login 程序在 tty 认证时执行  
- login.defs 相关：FAIL_DELAY=3（失败延时）、LOGIN_RETRIES=5、LOGIN_TIMEOUT=60  
- getty@tty1.service 运行中（tty2 被 sddm 图形会话占用）——字符链路现成可用，Ctrl+Alt+F1 即达  
  
## 通用知识  
  
- **链条分工**：agetty 只开终端+提示符（无认证）→ exec **login**（PAM 客户端）→ 认证过 → exec shell  
- login 与 login.defs 的关系：login.defs 管 login(1) 的行为（延时/重试/环境），**认证本身仍走 PAM**——两套配置并存易混  
- /etc/securetty：历史遗物，现代 PAM（pam_securetty）默认不限制 root 登录的 tty  
- 单用户/救援模式（systemd rescue/emergency）也是字符触发变体  
  
## 调查方法  
  
- `cat /etc/pam.d/login`；失败审计 `journalctl -b -t login`（FAILED LOGIN 记录）  
- 判定："tty 登不进但图形能进" → 本节点对比 图形环境/ 配置差异  
  
## 交叉  
  
- agetty/getty 按需实例化 → bootup-06-login阶段/字符登录；登录失败延时 → 账户/密码  
