# 授权管理  
  
路径：pam-授权管理  
定位：谁能、何时、从哪里、以什么方式进入系统——以及进入之后"谁能对什么做什么"  
来源：实测 DIR:/etc/pam.d（41 份）、FILE:/etc/passwd /etc/group /etc/shadow /etc/login.defs；TOOL:id, passwd, getcap  
验证：2026-10-25  
  
## 子节点  
  
- [账户/](账户/) — 账户/组/密码数据体系（[密码/](账户/密码/)、[锁定/](账户/锁定/)、[组/](账户/组/)）  
- [登录触发/](登录触发/) — 触发点全景：[图形环境/](登录触发/图形环境/)、[字符环境/](登录触发/字符环境/)、[远程与提权/](登录触发/远程与提权/)  
- [PAM/](PAM/) — 机制本体：[四类阶段/](PAM/四类阶段/)、[控制位/](PAM/控制位/)、[模块/](PAM/模块/)  
- [本机栈剖析/](本机栈剖析/) — 41 份 /etc/pam.d 的组织与逐行拆解  
- [权限模型/](权限模型/) — 运行时授权：DAC/ACL/capabilities/sudo/polkit/MAC  
  
## 历史实测（快照，勿作现状）
> 原分区：实测概要（2026-10-25）
快照日期：2026-10-25
  
- 35 账户 / 62 组；uid=0 仅 root；日常账户 aing（uid 1000）  
- ⚠ **aing 组成员过权**：∈ root(0)、disk(6)、kmem(9)、wheel(10)——root/disk/kmem 三组近乎等效 root，建议移除  
- 密码：aing 有密码（P），2026-07-19 修改，99999 天**永不过期**（chage 显示过期时间 2300 年）  
- PAM：41 份配置于 /etc/pam.d/；核心栈 system-auth = yescrypt + faillock + passwdqc + limits；兜底 other = pam_deny 全拒（安全默认 ✓）  
  
## 边界  
  
- 登录流程时序（谁在何时拉起登录器）→ bootup-系统启动/06-login阶段  
- 密钥/证书类认证（ssh-key）→ net-网络 / safe-安全；运行态审计 → health-系统健康  
