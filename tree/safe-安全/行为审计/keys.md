intent: 方法
alias: lsmod基线, 外联审计, 红旗分级, 异常监测, 谁动了文件, 爆破, 外部地址, 连着哪些  
keys: setuid, ld.so.preload, auditd, auth.log  
route: 特征码扫描→safe-安全/防rootkit; faillock 机制→pam-授权管理/PAM/模块  
scope: 本节点回答：行为面监测（auditd 缺位下的三件套替代链、周审清单判读、红旗信号分级、引入 auditd 的决策指引）  
not: 特征码扫描（→ 同目录/防rootkit）；faillock 机制（→ pam-授权管理/PAM/模块）  
