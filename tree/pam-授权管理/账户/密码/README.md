# 密码  
  
路径：pam-授权管理/账户/密码  
定位：密码的策略、哈希、过期、质量四要素（改密动作由 PAM password 阶段执行 → PAM/）  
来源：实测 TOOL:passwd, chage；FILE:/etc/login.defs, /etc/security/passwdqc.conf, /etc/shadow  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
```  
$ passwd -S aing  
aing P 2026-07-19 0 99999 7 -1     # 有密码；最小0天 最大99999天 警告7天 失效-1(从不)  
$ chage -l aing  
最近修改 2026-07-19 → 过期 2300-05-03（≈永不）→ 失效 从不  
```  
  
login.defs 关键值（策略上限，实际以 chage/shadow 为准）：  
  
| 项 | 值 | 含义 |  
|---|---|---|  
| PASS_MAX_DAYS | 99999 | ⚠ 永不强制更换 |  
| PASS_MIN_DAYS | 0 | 可连改 |  
| PASS_WARN_AGE | 7 | 提前 7 天警告 |  
| FAIL_DELAY / LOGIN_RETRIES / LOGIN_TIMEOUT | 3 / 5 / 60 | 失败延时/重试/超时 |  
  
- 哈希：**yescrypt**（system-auth 中 pam_unix 参数；shadow 第 2 字段 `$y$` 前缀）  
- 质量：pam_passwdqc + /etc/security/passwdqc.conf  
  
## 通用知识  
  
- **策略三层**：login.defs（useradd/passwd 默认）→ chage -m/-M/-W/-I（按账户覆写进 shadow）→ PAM password 阶段执行  
- **过期 vs 失效**：过期=必须改密仍可登录；失效（inactive）=彻底拒绝  
- 命令族：`passwd`（自改）、`chage -l/-d/-M`（策略）、`passwd -e`（立即过期强制改）  
  
## 调查方法  
  
- `passwd -S <user>`、`chage -l <user>`；`sudo grep <user> /etc/shadow`（看第 3-8 字段天数）  
