intent: 配置
alias: 身份数据, 用户账户, 有哪些用户, 账户体系, 管理员, 管理员是谁, 电脑的管理员  
keys: /etc/passwd, /etc/group, /etc/shadow, uid, useradd, usermod  
route: 认证动作→pam-授权管理/PAM; 密码策略→pam-授权管理/账户/密码; 锁定排查→pam-授权管理/账户/锁定  
scope: 本节点回答：身份数据底座（三文件体系与关键字段、uid=0 即 root 等效、账户操作工具与默认值来源）  
not: 认证动作（→ 同目录/../PAM）；密码策略（→ 同目录/密码）；锁定排查（→ 同目录/锁定）  
