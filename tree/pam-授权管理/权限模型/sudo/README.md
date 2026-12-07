# sudo  
  
路径：pam-授权管理/权限模型/sudo  
定位：命令级提权——谁、在哪台机、能以谁的身份跑什么命令（授权在 sudoers，认证走 PAM）  
来源：实测 TOOL:sudo -l, visudo；FILE:/etc/sudoers, /etc/sudoers.d/；DIR:/etc/pam.d/sudo, sudo-i  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- aing ∈ **wheel**（Gentoo 默认 sudoers 含 `%wheel ALL=(ALL:ALL) ALL`）→ 全量命令资格  
- /etc/pam.d/sudo、sudo-i：认证栈复用 system-auth（改密、账户、会话），无 password 段  
  
## 授权与认证的分工  
  
```  
sudo 执行判定 = sudoers 规则（能不能） + PAM 认证（是不是你，默认验自己密码 5 分钟记忆）  
```  
  
- 规则语法：`谁 主机=(以谁:跑组) 命令`；`NOPASSWD:`=免密（审计面 ⚠）  
- 编辑唯一正道：`visudo`（/etc/sudoers）+ 碎片目录 /etc/sudoers.d/（04*.conf 排序）  
- 日志：/var/log/auth.log 或 journalctl -t sudo（谁在何时跑了什么——sudo 的核心审计价值）  
  
## 通用知识  
  
- 与 su 对比（→ 登录触发/远程与提权）：sudo 验**自己**的密码、可回收可审计；su 共享目标密码  
- env_reset 默认开（环境变量白名单，env_keep）；`sudo -i` 模拟登录 shell（重置环境+目标主目录）  
- `sudo -l` 列出自己被授权的命令——排错第一步  
  
## 调查方法  
  
- `sudo -l`；`visudo -c`（语法检查）；`sudo -U <user> -l`（查他人，需权）  
- 判定："sudo 为什么不问密码" → 查 NOPASSWD / 时间戳（/run/sudo/ts）  
