keys: 基础服务, sysinit, journald, udevd, sockets.target, 按需激活, tmpfiles, dracut-shutdown
alias: 基础守护, 系统基础服务
scope: 本节点回答：包安装层静态拉起的基础守护集（sysinit 32 项/sockets 19 项/timers 实测清单与职能分组）
not: 服务运行态与失败排查（→ bootup-系统启动/05-init阶段 与 health-系统健康）；用户层自启（→ 同目录/../../运行级别 或 05-init阶段/unit编排）
