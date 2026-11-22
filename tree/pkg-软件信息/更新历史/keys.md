subject: 更新历史
intent: 状态
alias: 最近更新, 更新时间, 什么时候装的, 装了多久, 最近一次更新, 待重启, 内核更新, 新内核, 补丁
keys: emerge.log, /var/log/emerge.log, stat, uname -r, /usr/src/linux
route: 装卸升级操作→pkg-软件信息/安装与变更; 内核本体→OS-基础信息/内核
scope: 本节点回答：包变更历史与更新时间实测（emerge.log 时间戳判读、日志文件 mtime、已装包计数口径）与内核是否待重启判定（uname -r 对 /usr/src/linux）
not: 装卸升级的操作方法（→ pkg-软件信息/安装与变更）；内核本体（→ OS-基础信息/内核）
