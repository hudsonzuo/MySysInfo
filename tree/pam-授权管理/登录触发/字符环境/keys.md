intent: 配置, 排查  
alias: tty登录, 终端登录认证, tty登不进, 字符认证  
keys: login, login.defs, FAIL_DELAY, agetty, securetty, FAILED LOGIN  
route: agetty 时序→bootup-系统启动/06-login阶段/字符登录; 密码策略→pam-授权管理/账户/密码  
scope: 本节点回答：字符终端认证链（login 与 login.defs 并存分工、失败延时/重试实测、tty 登不进但图形能进的对比法）  
not: agetty 时序（→ bootup-系统启动/06-login阶段/字符登录）；密码策略（→ 同目录/../../账户/密码）  
