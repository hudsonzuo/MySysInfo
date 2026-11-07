intent: 原理, 状态  
alias: MAC随机化, 网络服务启动, 开机联网, 地址获取  
keys: NetworkManager, nmcli, dhcpcd, wpa_supplicant, DHCP, wlo1, enp2s0, resolv.conf, network-online  
route: 网络配置与通达检查→net-网络; 无线网卡硬件→floor-底层不变/硬件/网络  
scope: 本节点回答：init 期网络管理器启动与地址获取全程（NM 设备状态机逐跳、本机与 dhcpcd 并存实况、接口与 DNS 落地实测）  
not: 网络配置与通达检查（→ net-网络）；无线网卡硬件（→ floor-底层不变/硬件/网络）  
