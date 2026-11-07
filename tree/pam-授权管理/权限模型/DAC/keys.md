intent: 原理, 哪些  
alias: 文件权限, 读写执行, 属主, 权限位  
keys: rwx, chmod, chown, umask, setuid, setgid, sticky, namei  
route: 按用户细化授权→pam-授权管理/权限模型/ACL; 命令级提权→pam-授权管理/权限模型/sudo  
scope: 本节点回答：文件权限基石（rwx 三类身份判定顺序不叠加、特殊位三件与 setuid 审计、umask、逐目录穿透检查法）  
not: 按用户细化授权（→ 同目录/ACL）；命令级提权（→ 同目录/sudo）  
