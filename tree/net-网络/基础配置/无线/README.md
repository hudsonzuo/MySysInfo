# 无线  
  
路径：net-网络/基础配置/无线  
定位：WiFi 链路实况——关联状态、空中环境、射频开关（地址/路由面 → ../README.md）  
来源：实测 TOOL:nmcli, rfkill；FILE:/proc/net/wireless  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-26
  
- 关联：**CMCC-jtep**（wlo1，802-11-wireless，NM activated）→ 192.168.1.4  
- 射频开关：rfkill 双节点 **phy0（WLAN）/ hci0（蓝牙）均未封锁** ✓  
- 空中环境（nmcli dev wifi 扫描）：  
  
| SSID | 信号 | 安全 |  
|---|---|---|  
| CMCC-uT3h | 100 | WPA1 WPA2 |  
| CMCC-uT3h-5G-FAST | 90 | WPA1 WPA2 |  
| CU_XzRK | 79 | WPA1 WPA2 |  
  
  ——邻居密集（城域 WiFi 环境）；当前关联的 CMCC-jtep 未进信号前三  
- ⚠ 工具缺口：**iw 未安装**（链路层信号 dBm/速率/频宽直查不可用；`emerge iw` 后 `iw dev wlo1 link` 可补全）  
  
## 通用知识  
  
- **分工**：NM 管策略（连谁），**wpa_supplicant** 管 WPA 握手（被 NM 经 D-Bus 按需拉起 → bootup/05-init阶段/网络拉起）  
- **信号判读**：dBm 负值越小越好（-50 优 / -70 可用 / -80 边缘）；信号差先查距离/信道拥挤（2.4G 1/6/11 三不重叠）  
- MAC 随机化：扫描态随机、关联态按 NM 配置（bootup/网络拉起 实测见闻）  
- rfkill 软/硬封锁：硬封锁=BIOS/物理开关，软封锁=系统层可解（`rfkill unblock all`）  
  
## 调查方法  
  
- `nmcli -f SSID,SIGNAL,SECURITY dev wifi`；`cat /proc/net/wireless`（信号原始值）  
- `rfkill list`；装 iw 后：`iw dev wlo1 link / info`  
  
## 判定示例  
  
- "WiFi 慢/掉" → 本节点：信号→信道拥挤→驱动（OS-基础信息/内核/本机驱动）  
  
## 交叉  
  
- 硬件（Intel CNVi 700系）→ floor-底层不变/硬件/网络；拉起时序 → bootup/05-init阶段/网络拉起  
