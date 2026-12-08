# 远程与提权触发  
  
路径：pam-授权管理/登录触发/远程与提权  
定位：不占新终端的触发点——远程进入（sshd）与身份切换/提升（su/sudo/runuser）  
来源：实测 FILE:/etc/pam.d/sshd, su, su-l, sudo, sudo-i, runuser*  
验证：2026-10-25  
  
## 触发点对比  
  
| 触发 | pam.d | 特征 | 授权面 |  
|---|---|---|---|  
| sshd | sshd | 远程网络进入，开新会话 | sshd_config（Allow/DenyUsers）+ PAM |  
| su / su-l | su / su-l | 切到目标用户（默认 root），**知密即可**；su-l=模拟完整登录 | PAM（常限 wheel） |  
| sudo / sudo-i | sudo / sudo-i | 按规则授权执行，**知自己密**；sudo-i=登录 shell | **sudoers 主导**，PAM 只管认证 |  
| runuser | runuser* | root 内部降权工具，**免密**（调用者已是 root） | 无实质授权 |  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 五组配置均在 /etc/pam.d/（41 份之内）  
- aing ∈ wheel → sudo 资格 ✓（sudoers 细节 → 权限模型/sudo）  
- sshd.service 状态与网络面 → net-网络  
  
## 通用知识  
  
- **su 与 sudo 差异**：su 认"目标用户的密码"（共享秘密），sudo 认"自己的密码+规则授权"（可审计可回收）  
- sshd 的两层控制：sshd_config（能不能连/能不能登）在前，PAM 在后；排错先分层  
- 提权不注册新 logind 会话（无 seat/tty 变化），但有 PAM session 阶段（limits/env 照走）  
  
## 调查方法  
  
- `journalctl -b -t sudo`（sudo 审计日志）；`su -` vs `su` 差异（登录 shell 与环境重置）  
- 判定："su 为什么失败" → 本节点（wheel 限制？）+ PAM/模块/pam_wheel  
  
## 交叉  
  
- sudoers/polkit 提权模型 → 权限模型/；sshd 网络面 → net-网络安全  
