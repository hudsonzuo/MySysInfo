subject: 会话, 用户  
intent: 在跑, 哪些, 状态  
alias: 设备ACL, 电源动作, 会话Class, 会话追踪, 座位, 登录会话, 会话状态, 哪些用户在线, 登录着的用户  
keys: logind, loginctl, seat, polkit, linger, KillUserProcesses, IdleHint  
route: PAM 认证→pam-授权管理; 用户级 systemd→bootup-系统启动/07-用户会话阶段/用户级systemd  
scope: 本节点回答：logind 会话管理收口（当前会话实测字段、seat/设备 ACL、电源授权链、linger、多会话 Active 语义）  
not: PAM 认证（→ pam-授权管理）；用户级 systemd（→ bootup-系统启动/07-用户会话阶段/用户级systemd）  
