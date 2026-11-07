intent: 配置, 排查  
alias: 锁屏解锁, 桌面登录认证, 密码弹窗失败, 图形认证  
keys: sddm, keyring, kwallet, greeter, autologin, kde-fingerprint  
route: sddm 图形栈时序→bootup-系统启动/06-login阶段/图形登录; PAM 语法→pam-授权管理/PAM  
scope: 本节点回答：图形认证链（sddm 族配置实测、密钥环/钱包随登录解锁、greeter 与 autologin 机制、锁屏走不同配置的坑）  
not: sddm 图形栈时序（→ bootup-系统启动/06-login阶段/图形登录）；PAM 语法（→ 同目录/../PAM）  
