# 图形环境触发  
  
路径：pam-授权管理/登录触发/图形环境  
定位：sddm 拉起的图形认证链（流程时序 → bootup-系统启动/06-login阶段/图形登录；本节点只管认证侧）  
来源：实测 FILE:/etc/pam.d/sddm, sddm-greeter, sddm-autologin, kde  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- pam.d/sddm：auth/account/password/session 四阶段均 `substack system-login`（复用核心栈，见 本机栈剖析/）  
- 会话栈 extras：pam_gnome_keyring.so / pam_kwallet5.so（登录密码顺带解锁密钥环/钱包；⚠ 本机 gkr 报错案例 → 本机栈剖析/报错案例.md）  
- 相关配置族：sddm / sddm-greeter（登录界面自身）/ sddm-autologin（免密登录）/ kde / kde-fingerprint / kde-smartcard（会话解锁）  
  
## 通用知识  
  
- **greeter 也是 PAM 客户端**：sddm-greeter 起的登录界面进程，认证却由 sddm 主进程代行  
- **autologin 栈**：sddm-autologin 用 pam_permit 类配置**免密**——安全代价大，本机未启用  
- 图形锁屏解锁（kde-fingerprint/kde-smartcard）与登录走**不同配置**，排查勿混  
  
## 调查方法  
  
- `cat /etc/pam.d/sddm`；`journalctl -b -u sddm`（认证成败时间线）  
- 判定："桌面弹密码后失败" → 本节点 + PAM/控制位（看栈走行）  
  
## 交叉  
  
- sddm 配置与会话选择 → bootup-06-login阶段/图形登录；logind 会话注册 → 同处/会话管理  
