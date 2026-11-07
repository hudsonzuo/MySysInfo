intent: 报错, 排查  
alias: pam排错, 登录报错, pam报错, 密钥环报错  
keys: gkr-pam, gnome-keyring, keyring, daemon control file, journalctl -b | grep pam  
route: keyring 自启动项→bootup-系统启动/07-用户会话阶段/XDG自启动; 栈的组织→pam-授权管理/本机栈剖析  
scope: 本节点回答：PAM 报错实战（gkr-pam 案例机理与两种处置、报错≠登录失败的分级判断、四步排错通法）  
not: 栈的组织（→ 同目录/..本机栈剖析）；keyring 自启动项（→ bootup-系统启动/07-用户会话阶段/XDG自启动）  
