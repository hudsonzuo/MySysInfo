# 有线  
  
路径：net-网络/基础配置/有线  
定位：enp2s0 有线口实况与启用路径（当前无载波闲置）  
来源：实测 TOOL:ip, ethtool；DIR:/sys/class/net/enp2s0/device/driver  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-26
  
```  
$ ip link show enp2s0  
<NO-CARRIER,BROADCAST,MULTICAST,UP> mtu 1500 qdisc fq_codel state DOWN  
  link/ether a4:0c:66:28:da:c8  
$ ethtool enp2s0  
  Speed: Unknown!  Duplex: Unknown!  Auto-negotiation: on  Link detected: no  
驱动：r8169（内核自带；硬件 Realtek RTL8125 2.5GbE，见 floor/硬件/网络）  
```  
  
- 状态解读：口已 UP（软件层就绪）但 **NO-CARRIER**（未插线/对端无响应）——一切速率项 Unknown 皆因无载波  
  
## 通用知识  
  
- **启用路径**：插线 → 载波协商（自协商定速率/双工）→ NM 自动发起 DHCP（⚠ 本机 dhcpcd 与 NM 并存，插线即抢租约，先 `systemctl disable --now dhcpcd`，见 bootup/05-init阶段/网络拉起）  
- **2.5G 达成条件**：对端 2.5G 口 + Cat5e 以上线 + 驱动支持；任一短板掉到 1G/100M  
- **r8169 vs r8125**：内核 r8169 已支持 RTL8125（本机现状）；Realtek 官方 r8125 驱动为可选替代（性能差异场景化）  
- qdisc fq_codel：默认排队规则（抗缓冲膨胀）；MTU 1500 标准（巨型帧另议）  
  
## 调查方法  
  
- 插线后：`ethtool enp2s0`（Speed/Duplex/Link 三件套）+ `ip -br a`（NM 是否已取址）  
- 驱动确认：`readlink /sys/class/net/enp2s0/device/driver`；协商异常换线/换口排除物理层  
  
## 判定示例  
  
- "有线怎么用/能跑多快" → 本节点（插线即用，速率看协商三件套）  
- "插了线没反应" → 本节点：载波→NM→⚠ dhcpcd 冲突链逐项  
  
## 交叉  
  
- 2.5GbE 硬件 → floor-底层不变/硬件/网络；DHCP/管理器 → bootup/05-init阶段/网络拉起  
