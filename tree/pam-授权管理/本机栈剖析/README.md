# 本机栈剖析  
  
路径：pam-授权管理/本机栈剖析  
定位：/etc/pam.d/ 41 份配置的组织方式、编排模式与拆解（机制本体 → ../PAM/）  
来源：实测 DIR:/etc/pam.d（41 项，2026-10-25 复核）  
验证：2026-10-25  
  
## 41 项分族  
  
| 族 | 成员 | 编排特点 |  
|---|---|---|  
| 核心栈 | **system-auth** → system-login → system-local-login / system-remote-login | 被各入口 substack 复用，改这里=改全局 |  
| 图形 | sddm、sddm-greeter、sddm-autologin、kde、kde-fingerprint、kde-smartcard | substack system-login + keyring 行 |  
| 字符 | login | 引 system-local-login |  
| 提权 | su、su-l、sudo、sudo-i、runuser、runuser-l | **无 password 组**（不改密） |  
| 自服务 | passwd、chfn、chsh、chpasswd、newusers、shadow | 以 password 组为主 |  
| 远程 | sshd、ppp、imap*、pop* | 引 system-remote-login |  
| 系统服务 | systemd-user、crond、cups、groupmems | 各自精简栈 |  
| 兜底 | other = 四阶段 pam_deny 全拒 | 无配置程序的安全默认 ✓ |  
| 待调查 | **pam_demo**（自定义，非发行版标配） | 来源与用途待查 |  
  
## 编排三模式  
  
1. **substack 复用**（sddm 四段全 substack system-login）：一处修改全局生效  
2. **差异叠加**：在 substack 之外加私有行（如 sddm 的 keyring、sudo 的 keepenv）  
3. **自含精简栈**（other/pam_demo）：不入族，独立四行  
  
## 子节点  
  
- [system-auth逐行.md](system-auth逐行.md) — 核心栈 10 行逐行拆解  
- [报错案例.md](报错案例.md) — gkr-pam 报错等实战排错  
  
## 调查方法  
  
- 全景：`ls /etc/pam.d/`；引用关系：`grep -l system-auth /etc/pam.d/*`  
- 汇总预览：`grep -H . /etc/pam.d/login`（含 substack 展开）  
