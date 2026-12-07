# 网络  
  
路径：底层不变/硬件/网络  
来源：实测 TOOL:lspci, TOOL:ip link  
验证：2026-10-24  
  
网络硬件大类（有线/无线/蓝牙射频）。  
  
## 子节点  
  
- [有线网卡.md](有线网卡.md)、[无线网卡.md](无线网卡.md)、[蓝牙.md](蓝牙.md)  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 接口 | 硬件 | 状态 |  
|---|---|---|  
| enp2s0 | Realtek **RTL8125 2.5GbE**（00:1d.0） | UP 但 NO-CARRIER |  
| wlo1 | Intel CNVi WiFi 700系（AX201） | UP，192.168.1.4 |  
| 蓝牙 | AX201 内置射频 | 硬件在，服务 inactive |  
  
- 命名规则：predictable names（enp2s0=PCI总线2槽0、wlo1=WLAN）  
- 运行配置/通达见 net-网络  
