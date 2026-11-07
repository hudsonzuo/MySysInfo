# 四类阶段  
  
路径：pam-授权管理/PAM/四类阶段  
定位：type 的四种取值——一次完整登录依次走过的四个关卡  
来源：FILE:man 5 pam.conf；实测 system-auth 四段结构  
验证：2026-10-25  
  
## 四类语义  
  
| type | 回答的问题 | 本机典型模块（system-auth） |  
|---|---|---|  
| **auth** | 你是谁？（认证：验密码/令牌） | pam_env、pam_faillock、pam_unix |  
| **account** | 你能用吗？（许可：过期/锁定/时段/来源） | pam_unix（查过期）、pam_faillock |  
| **password** | 怎么改密？（凭据更新） | pam_passwdqc、pam_unix |  
| **session** | 进出前后做什么（环境/限额/钥匙环） | pam_limits、pam_env、pam_unix |  
  
## 流转（一次 login）  
  
```  
auth（验密）→ account（账户许可）→ [起会话] session 第1轮（setcred/env/limits）  
   → 用户工作 → session 第2轮（close：清理/解锁 keyring 收尾）  
password 阶段仅在 passwd/sddm 改密等场景触发，不在登录路径上  
```  
  
## 易混点  
  
- **auth 管认证、account 管资格**："密码对但账户过期"= auth 过、account 拒  
- setcredentials 与 session 分开：凭据（组身份等）在 auth 成功后即可建立（→ 账户/组 的 initgroups 时机）  
- 模块**支持**四类≠**配置里四类都写**：如 pam_limits 仅出现在 session 行  
  
## 交叉  
  
- 各阶段失败如何汇总 → 控制位/；本机四段实例 → ../本机栈剖析/system-auth逐行.md  
