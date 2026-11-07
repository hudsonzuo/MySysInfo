subject: 服务, 守护进程  
intent: 在跑, 哪些, 清单  
alias: 按需激活, 基础守护, 系统基础服务, 正在运行, 在跑, 哪些服务  
keys: sysinit, journald, udevd, sockets.target, tmpfiles, dracut-shutdown  
route: 服务失败排查→health-系统健康; 服务启动时序→bootup-系统启动/05-init阶段; 用户层自启→OS-基础信息/init系统/运行级别; 用户层自启→bootup-系统启动/05-init阶段/unit编排  
scope: 本节点回答：基础守护集与运行中的服务清单（sysinit 32 项/sockets 19 项静态拉起实测、systemctl 运行态查询、职能分组）  
not: 服务失败排查（→ health-系统健康）；启动时序与本次启动实况（→ bootup-系统启动/05-init阶段）；用户层自启（→ 同目录/../../运行级别 或 05-init阶段/unit编排）  
