subject: ssh服务
intent: 配置, 状态
alias: SSH端口, sshd配置, SSH配置, root登录, 允不允许root, 密码认证, 远程登录, SSH会话, ssh服务端口
keys: sshd_config, PermitRootLogin, PasswordAuthentication, Port, sshd, 22端口
route: 服务运行面→OS-基础信息/init系统/基础服务; 防火墙对22口的影响→net-网络/网络安全
scope: 本节点回答：sshd 服务面三问实测（监听端口/是否允许root直接登录/是否启用密码认证、活动SSH会话数；sshd_config 项读法与默认值）
not: 服务启停机制（→ OS-基础信息/init系统/基础服务）；防火墙规则（→ net-网络/网络安全）
