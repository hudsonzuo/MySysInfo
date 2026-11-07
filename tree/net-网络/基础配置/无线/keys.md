intent: 状态, 排查  
alias: 信号, 信道, wifi配置, 无线网卡, WiFi慢, 掉线  
keys: WiFi, wlo1, SSID, dBm, rfkill, wpa_supplicant, iw  
route: 无线硬件→floor-底层不变/硬件/网络; 拉起时序→bootup-系统启动/05-init阶段/网络拉起; 地址路由面→net-网络/基础配置  
scope: 本节点回答：WiFi 链路实况（关联状态、空中环境扫描、射频开关、信号判读基准、iw 未装的工具缺口）  
not: 地址路由面（→ 同目录/..基础配置）；无线硬件（→ floor-底层不变/硬件/网络）；拉起时序（→ bootup-系统启动/05-init阶段/网络拉起）  
