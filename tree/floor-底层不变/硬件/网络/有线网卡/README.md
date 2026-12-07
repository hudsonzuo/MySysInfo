# 有线网卡  
  
路径：底层不变/硬件/网络/有线网卡  
来源：实测 TOOL:lshw, TOOL:ip link  
验证：2026-10-24（lshw 对照修正：非千兆）  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- enp2s0：**Realtek RTL8125 2.5GbE**（rev 05，主板集成，**02:00.0** = Root Port #15 下游），MAC a4:0c:66:28:da:c8，NIC 固件 rtl8125b-2_0.0.2  
- 能力：10/100/1000/2500 自协商（lshw root：capacity 2500Mbit/s）  
- 位置更正：lshw 显示其 PCI 路径 /0/100/1d/0；此前误记为"板载千兆"  
- 状态：UP 但 **NO-CARRIER**（未插线/对端无电）；驱动 r8169 已加载  
  
## 通用知识  
  
- TOOL:ethtool enp2s0 查协商速率（能力 2.5Gbps，对端为千兆时协商 1G）  
- NetworkManager 托管（autoconnect），插线即 DHCP  
  
## 工具  
  
TOOL:`lshw -C network -short`（总线拓扑）、`ethtool`  
