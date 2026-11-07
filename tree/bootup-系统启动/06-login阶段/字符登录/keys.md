intent: 配置, 原理  
alias: 字符终端登录, 命令行登录, 控制台登录, tty切换  
keys: agetty, getty@, login, login.defs, FAIL_DELAY, tty, chvt, /etc/profile, profile.d, bash_profile  
route: PAM 认证→pam-授权管理; 图形会话→bootup-系统启动/06-login阶段/图形登录  
scope: 本节点回答：字符登录备链（agetty 按需实例化、login.defs 关键项、shell 初始化链与环境变量注入源）  
not: PAM 认证（→ pam-授权管理）；图形会话（→ 同目录/图形登录）  
