intent: 哪些, 原理  
alias: 用户级unit, 用户实例, 用户服务, 免登录常驻  
keys: linger, environment.d, user@.service, xdg-desktop-autostart, systemd --user, systemctl --user  
route: 系统级服务编排→bootup-系统启动/05-init阶段/unit编排; 会话生命周期→bootup-系统启动/06-login阶段/会话管理  
scope: 本节点回答：systemd --user 实例（用户单元与目录优先级、环境注入、lingering 机制与本机实测）  
not: 系统级服务编排（→ bootup-系统启动/05-init阶段/unit编排）；会话生命周期（→ 06-login阶段/会话管理）  
