# 锁定  
  
路径：pam-授权管理/账户/锁定  
定位：账户"进不来"的两类原因——管理员静态锁定 vs 防爆破动态锁定（faillock）  
来源：实测 FILE:/etc/shadow；TOOL:passwd, faillock  
验证：2026-10-25  
  
## 静态锁定（shadow 层，管理员手为）  
  
- shadow 第 2 字段前缀：`!` = **锁定**（有哈希但认证必败）、`*` = 从未设密（不可密码登录）、`!哈希` 与 `!!` 同理  
- `passwd -S <user>`：`L`=锁定、`K`? 实为 `P`/`L`/`NP` 三态  
- 操作：`passwd -l / -u`（锁/解锁）、`usermod -L / -U` 等效  
  
## 动态锁定（PAM 层，pam_faillock 自动为）  
  
- 连续认证失败 N 次（deny=）→ 临时拒绝，`faillock --user <user>` 可查/清  
- 与静态锁定区别：**自动恢复**（unlock_time）、记录在 /run/faillock（非 shadow）  
- 本机：system-auth 两处 faillock（preauth + authfail），机制细节 → PAM/模块/  
  
## 判定链："这个账户为什么登不上"  
  
1. shadow 前缀有无 `!`/`*`（静态锁）→ `passwd -S`  
2. `faillock --user`（动态锁）  
3. 账户/密码过期（→ 密码/）  
4. 以上皆无 → 走 PAM/ 排错（pam_time、access.conf 等）  
