# 模块  
  
路径：pam-授权管理/PAM/模块  
定位：pam_*.so 动态库——认证逻辑的实际执行者；理解框架 + 本机在用清单（后续每模块一页）  
来源：实测 DIR:/usr/lib*/security/、/etc/security/；FILE:各 man pam_*  
验证：2026-10-25  
  
## 模块理解框架（读任何 pam 模块的六步）  
  
1. **支持的功能类型**：pam_unix 四类全支持；pam_nologin 仅 auth+account；pam_limits 仅 session  
2. **运行的功能类型**：一行配置触发一次调用，只能是其一  
3. **模块参数**：与功能类型有内在对应（如 pam_unix 的 yescrypt 只在 password 行生效）  
4. **模块配置文件**：不一定有；有则与库名对应——pam_limits.so→limits.conf、pam_passwdqc.so→passwdqc.conf（均在 /etc/security/）  
5. **helper 程序**：需要 root 权限的操作交 helper（避免 setuid 全程提权）——本机 pam_unix → **/sbin/unix_chkpwd**  
6. 每模块有手册：`man pam_env`、`man pam_env.conf`  
  
## 历史实测（快照，勿作现状）
> 原分区：本机在用模块清单（system-auth 及常见栈实测）
快照日期：2026-10-25
  
| 模块 | 阶段 | 职责 | 配置文件 |  
|---|---|---|---|  
| pam_unix | 全四类 | 本地密码认证/账户检查/改密/会话记录 | shadow/passwd（yescrypt） |  
| pam_faillock | auth+account | 防爆破动态锁定 | /etc/security/faillock.conf |  
| pam_passwdqc | password | 密码质量 | /etc/security/passwdqc.conf |  
| pam_limits | session | 资源限额 | /etc/security/limits.d/ |  
| pam_env | auth+session | 环境变量注入 | /etc/security/pam_env.conf |  
| pam_nologin / pam_deny / pam_permit | auth+account | 拒绝非 root 登录 / 全拒 / 全允 | — |  
| pam_gnome_keyring / pam_kwallet5 | session | 登录密码解锁密钥环 | （sddm 栈） |  
| pam_time / pam_access / pam_securetty / pam_wheel | account/auth | 时段/来源/tty/wheel 限制 | time.conf / access.conf / securetty |  
  
## 调查方法  
  
- `ls /usr/lib*/security/pam_*.so | wc -l`（可用模块面）；`man pam_<名>`  
- helper 确认：`ls -l /sbin/unix_chkpwd`（属 root:auth，模式 0755 非 setuid——依赖 pam 调用态）  
  
## 子节点规划（待建）  
  
- 每模块一页：pam_unix.md、pam_faillock.md、pam_passwdqc.md、pam_limits.md …  
  
## 交叉  
  
- 谁在调用这些模块 → ../本机栈剖析/；faillock 与账户锁定 → ../账户/锁定/  
