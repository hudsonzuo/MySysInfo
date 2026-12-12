# 基础配置  
  
路径：net-网络/基础配置  
定位：接口/地址/路由/DNS 的静态面貌与 NM 管理关系（拉起时序 → bootup/05-init阶段/网络拉起）  
来源：实测 TOOL:ip, nmcli, ifconfig, route；FILE:/etc/resolv.conf  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-26
  
```  
$ ip -br addr / ip route  
wlo1    UP    192.168.1.4/24        # WiFi "CMCC-jtep"（802-11-wireless，NM activated）  
enp2s0  DOWN                       # 有线无载波  
default via 192.168.1.1 dev wlo1 proto dhcp metric 600  
192.168.1.0/24 dev wlo1 proto kernel scope link  
```  
  
- 管理器：NetworkManager（`nmcli c s --active`：CMCC-jtep + lo 两连接）  
- DNS：NM 按 DHCP 下发直写 /etc/resolv.conf → `nameserver 192.168.1.1`（本机**无 systemd-resolved**）  
- 空中邻居（nmcli dev wifi）：CMCC-uT3h（100%）、CMCC-uT3h-5G-FAST（90%）、CU_XzRK（79%）等——当前关联的 CMCC-jtep 信号一般  
- 本机无网络代理（http/https_proxy 均无）  
  
## 通用知识  
  
- **两代工具**：iproute2（ip/ss，主力）vs net-tools（ifconfig/netstat，兼容残留）  
- **NM 概念分层**：device（物理口）↔ connection（配置档，可多份切换）；DHCP 租约由 NM 内建客户端获取  
- metric：多默认路由的优先级（曾实测 600/3003 双栈）  
- 手工改 ip 是临时的——持久化必经 NM（nmcli con mod）或 networkd（本机未用）  
  
## 调查方法  
  
- `ip -br a` / `ip r`；`nmcli device status` / `nmcli -f ... dev wifi list`  
- DNS 链路：resolv.conf 内容 + 上游可达（→ 通达检查/）  

## 历史实测（快照，勿作现状）
> 原分区：网络类内核参数（2026-11-22 实测）
快照日期：2026-11-22

提问"某网络参数当前生效值"时：sysctl 点键与 /proc 路径双口径，点键报错时改文件路径。

| 参数 | 实测 | 判读 |  
|---|---|---|  
| net.ipv4.tcp_tw_reuse | `sysctl net.ipv4.tcp_tw_reuse` → **2** | 2=仅对 loopback 生效的严格模式（内核新语义） |  
| net.core.somaxconn | `cat /proc/sys/net/core/somaxconn` → **4096** | listen 积压上限；配套 `cat /proc/sys/net/ipv4/tcp_max_syn_backlog` → 1024 |  

```
sysctl net.ipv4.tcp_tw_reuse
cat /proc/sys/net/core/somaxconn
cat /proc/sys/net/ipv4/tcp_max_syn_backlog
```

## 子节点  
  
- [无线/](无线/) — WiFi 关联/空中环境/rfkill（⚠ iw 未装，信号直查受限）  
- [有线/](有线/) — enp2s0（r8169/RTL8125，无载波闲置）与启用路径  
  
## 交叉  
  
- 拉起时序与状态机 → bootup/05-init阶段/网络拉起；网卡硬件 → floor/硬件/网络  
