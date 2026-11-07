# system-auth 逐行拆解  
  
路径：pam-授权管理/本机栈剖析/system-auth逐行  
来源：实测 FILE:/etc/system-auth → /etc/pam.d/system-auth（2026-10-25 复核）  
验证：2026-10-25  
  
核心栈全文（被 system-login substack 引用，进而服务几乎所有登录入口）：  
  
## auth 段（你是谁）  
  
```  
auth     required   pam_env.so  
```  
> 注入环境变量（pam_env.conf），失败不阻断。  
  
```  
auth     requisite  pam_faillock.so preauth  
```  
> **preauth**：验密前先查动态锁——已锁当场出局（requisite），未锁记账预埋。  
  
```  
auth     [success=1 new_authtok_reqd=1 ignore=ignore default=bad] pam_unix.so nullok try_first_pass  
```  
> 主认证：验 yescrypt 哈希。`success=1` 成功则**跳过下一行**；`try_first_pass` 复用先前输入；`nullok` 放行空密码（⚠ 弱化点）。  
  
```  
auth     [default=die] pam_faillock.so authfail  
```  
> 仅在 pam_unix 失败时到达：记一次失败（deny= 阈值即锁），`die` 当场终止。  
  
## account 段（你能用吗）  
  
```  
account  required   pam_unix.so        # 过期/失效检查（读 shadow 天数字段）  
account  required   pam_faillock.so    # 二次核对动态锁  
```  
  
## password 段（怎么改密）  
  
```  
password required   pam_passwdqc.so config=/etc/security/passwdqc.conf   # 新密码质量闸  
password required   pam_unix.so try_first_pass shadow use_authtok nullok yescrypt  
```  
> `use_authtok`：强制使用上一行（passwdqc）已审的新密码，不得另收——**行序即依赖**。  
  
## session 段（进出前后）  
  
```  
session  required   pam_limits.so      # 资源限额（limits.d）  
session  required   pam_env.so         # 会话环境  
session  required   pam_unix.so        # 记录会话日志（utmp/wtmp）  
```  
  
## 走栈预演  
  
- 密码对：faillock preauth 过 → unix success=1 跳过 authfail → account 双过 → 会话  
- 密码错：unix default=bad → 落到 authfail 记账 → die 终止  
- 连错达阈值：下次登录 preauth 即 requisite 拒（进不了 unix 行）  
