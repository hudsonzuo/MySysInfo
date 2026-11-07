intent: 哪些  
alias: 用户会话, 桌面会话, 登录后阶段, 会话拉起, 桌面拉起  
keys: XDG, autostart, PipeWire, Plasma, environment.d, udisks2, Kactivitymanagerd, systemd --user  
route: XDG 自启动细问→bootup-系统启动/07-用户会话阶段/XDG自启动; 运行态监控→health-系统健康  
scope: 本节点回答：登录成功后的用户会话总览（用户级 systemd、XDG 自启动、音频/外设等会话子系统的落点与本机实测）  
not: XDG 自启动细问（→ 同目录/XDG自启动）；运行态监控（→ health-系统健康）  
