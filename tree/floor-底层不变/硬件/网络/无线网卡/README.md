# 无线网卡  
  
路径：底层不变/硬件/网络/无线网卡  
来源：实测 TOOL:lspci, nmcli  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- wlo1：Intel 700 Series Chipset **CNVi WiFi**（rev 11），AX201 方案（WiFi6 2×2），主板集成，MAC 20:bd:1d:39:36:bd  
- 驱动 iwlwifi，固件 `so-a0-hr-b0-89.uc`（89.735b75a4.0，lshw root）  
- 当前连接：AP "CMCC-jtep"，192.168.1.4/24（DHCP）  
- NetworkManager + wpa_supplicant 托管；iwd 未用  
  
## 通用知识  
  
- TOOL:nmcli device wifi list / connect；信号 iw dev wlo1 link  
- CNVi = CPU 内集成射频控制 + 主板配套模块  
