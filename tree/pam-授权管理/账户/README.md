# 账户  
  
路径：pam-授权管理/账户  
定位：身份的数据底座——/etc/passwd、/etc/group、/etc/shadow 三文件体系与账户生命周期（认证动作本身归 PAM/）  
来源：实测 FILE:/etc/passwd（35 行）、/etc/group（62 组）、/etc/shadow（root-only）  
验证：2026-10-25  
  
## 数据文件体系  
  
| 文件 | 内容 | 关键字段 |  
|---|---|---|  
| /etc/passwd | 账户名→uid/gid→shell | 第 3 字段 uid（**0 即 root 等效**，本机仅 root） |  
| /etc/group | 组→gid→成员列表 | wheel=sudo 资格；root/disk/kmem=高危组 |  
| /etc/shadow | 密码哈希+策略（root-only） | 第 2 字段：`!`锁定 / `*`无密码 / 哈希；后接策略字段 |  
  
- 字段权威解释：`man 5 passwd / group / shadow`  
- 账户操作工具：useradd/usermod/passwd（默认值受 /etc/default/useradd 调控）  
- 哈希算法由 system-auth 的 pam_unix 参数决定（本机 yescrypt）  
  
## 子节点  
  
- [密码/](密码/) — 策略（login.defs）、过期（chage）、质量（passwdqc）  
- [锁定/](锁定/) — 静态锁定 vs 动态防爆破（faillock）  
- [组/](组/) — 组成员身份与权限含义（⚠ aing 过权待处理）  
  
## 判定示例  
  
- "密码/账户是否过期" → 密码/（`passwd -S`、`chage -l`），不涉及 PAM  
- "账户是否被锁定" → 锁定/  
- "是否允许该用户此时登录" → PAM/模块/pam_time（/etc/security/time.conf）  
