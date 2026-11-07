intent: 排查, 状态  
alias: shadow前缀, 防爆破, 登不上, 账户被锁, 为什么登不上, 被锁定了吗  
keys: faillock, unlock_time, passwd -l  
route: 密码过期→pam-授权管理/账户/密码; PAM 栈级排错→pam-授权管理/PAM  
scope: 本节点回答：账户进不来的两类原因（静态锁定 shadow 前缀 vs 动态 faillock 防爆破、四步判定链）  
not: 密码过期（→ 同目录/密码）；PAM 栈级排错（→ 同目录/../../PAM）  
