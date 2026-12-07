subject: 网关  
intent: 配置
alias: 路由, 网络配置, IP地址, DNS配置, 内核网络参数, tcp_tw_reuse, somaxconn, sysctl, 域名解析, 解析到的地址, 租来的, 固定的IP, DHCP租约  
keys: resolv.conf, nameserver, DNS, nmcli, metric, ip -br, default via, /proc/sys/net  
route: 拉起时序→bootup-系统启动/05-init阶段/网络拉起; DNS 可达性→net-网络/通达检查  
scope: 本节点回答：接口/地址/路由/DNS 静态面貌（本机实测、NM 概念分层与持久化正道、两代工具对照）与网络类内核参数读数（tcp_tw_reuse/somaxconn 等）  
not: 拉起时序（→ bootup-系统启动/05-init阶段/网络拉起）；无线/有线细问（→ 同目录子节点）；DNS 可达性（→ 同目录/通达检查）  
