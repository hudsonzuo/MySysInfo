intent: 配置
alias: 启动级别, 默认目标, 默认图形界面, 开机默认进  
keys: target, default.target, graphical, multi-user, rescue, get-default, set-default, isolate, runlevel  
route: 具体哪些服务被拉起→OS-基础信息/init系统/基础服务; 具体哪些服务被拉起→bootup-系统启动/05-init阶段/unit编排  
scope: 本节点回答：systemd target 层级与运行级别语义（default.target 实测、拉起链、sysv runlevel 对照表、查改默认与切换操作）  
not: 具体哪些服务被拉起（→ 同目录/基础服务 与 bootup-系统启动/05-init阶段/unit编排）  
