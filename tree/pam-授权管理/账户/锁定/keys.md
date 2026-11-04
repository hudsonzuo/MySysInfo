keys: 锁定, passwd -l, faillock, shadow前缀, 防爆破, unlock_time, 登不上
alias: 账户被锁, 为什么登不上, 被锁定了吗
scope: 本节点回答：账户进不来的两类原因（静态锁定 shadow 前缀 vs 动态 faillock 防爆破、四步判定链）
not: 密码过期（→ 同目录/密码）；PAM 栈级排错（→ 同目录/../../PAM）
