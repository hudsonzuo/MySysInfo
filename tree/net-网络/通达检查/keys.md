subject: 网关  
intent: 排查, 方法  
alias: DNS解析, 四层检查, 网络不通, 上不了网, 通不通, 连不上  
keys: ping, nslookup, dig, host, traceroute, nc  
route: 防火墙拦截→net-网络/网络安全; 端口监听面→net-网络/端口与负载; 无线信号→net-网络/基础配置/无线  
scope: 本节点回答：网络不通时的分层定位法（域名解析→IP 通达→路径→端口四层、先 DNS 后 IP 方法论、本机链条实况）  
not: 防火墙拦截（→ 同目录/网络安全）；端口监听面（→ 同目录/端口与负载）；无线信号（→ 同目录/基础配置/无线）  
