subject: 端口  
intent: 状态, 排查
alias: 监听, 重传率, 开了什么端口, 谁连着我, 端口监听, 被扫描, conntrack, 连接跟踪, 连接总数, TCP连接数, TIME_WAIT数量, timewait, 连接数  
keys: ss, nmap, nstat, established, TIME-WAIT, CLOSE-WAIT, nf_conntrack_count, ss -s,  
route: 防火墙规则→net-网络/网络安全; 系统资源侧→health-系统健康/资源占用  
scope: 本节点回答：本机对外暴露面与协议负载（监听/连接/外部扫描工具三角、TCP 状态诊断与 TIME_WAIT/连接计数、conntrack 表用量、重传率判读、"服务外面连不上"排错链）  
not: 防火墙规则（→ 同目录/网络安全）；系统资源侧（→ health-系统健康/资源占用）  
