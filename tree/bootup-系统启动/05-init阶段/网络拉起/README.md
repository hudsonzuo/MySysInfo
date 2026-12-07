# 网络拉起  
  
路径：bootup-系统启动/05-init阶段/网络拉起  
定位：init 期网络管理器启动、接口状态机推进、地址获取的全过程（网络配置/通达/端口知识 → net-网络；网卡驱动枚举 → 03-内核阶段/硬件驱起）  
来源：实测 TOOL:nmcli, systemctl, journalctl, ip；FILE:/etc/resolv.conf  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
### 服务并存实况  
  
| 服务 | enabled | active | 实况 |  
|---|---|---|---|  
| NetworkManager（+dispatcher/+wait-online） | ✓ | ✓ | 主管理器 |  
| dhcpcd | ✓ | ✓ | **空转**（日志 "no interfaces have a carrier"）——⚠ enp2s0 一旦插线将与 NM 竞争 DHCP，建议二选一 |  
| wpa_supplicant | ✗ | ✓ | 被 NM 经 D-Bus 按需激活（enable 与否无关） |  
  
### 接口与地址  
  
- wlo1：已连接 "CMCC-jtep"（192.168.1.4/24，DHCP）；enp2s0：**不可用**（无载波）；lo 由 NM "外部管理"  
- DNS：**无 systemd-resolved**（resolvectl 连不上），NM 直写 `/etc/resolv.conf` → nameserver 192.168.1.1  
  
### 拉起时序（2026-10-24 本次开机，journalctl -u NetworkManager）  
  
```  
17:41:19  systemd 启动 NM 与 dhcpcd（并行）  
17:41:20  NM 状态机：rfkill 检查(WiFi enabled) → lo 接管 → enp2s0 unavailable(无载波)  
          → wlo1 扫描(MAC 随机化 DE:82:…) → 关联 CMCC-jtep → 内建 DHCP 获取 192.168.1.4  
```  
  
- NM 与 sddm **同秒**就绪：NM 不阻塞 graphical.target（wait-online 只约束 network-online.target 的依赖者）  
  
## 通用知识  
  
- **NM 设备状态机**：unmanaged → unavailable → disconnected → prepare → config → ip-config → activated（日志逐跳打印，排查对照此链）  
- **网络就绪三层语义**：接口 up ≠ 有地址 ≠ network-online.target；wait-online 默认 30s 超时不阻断  
- **双管理器并存**（NM+dhcpcd）：谁先取租约谁生效，行为不确定——保留 NM 时应 `systemctl disable --now dhcpcd`  
- WiFi MAC 随机化：扫描态随机、关联态按配置（mac-randomization）  
  
## 调查方法  
  
- `nmcli general status` / `nmcli device status` / `ip -br addr`  
- `journalctl -b -u NetworkManager`（状态机全程）；DHCP 结果 `nmcli device show wlo1`  
- DNS 生效链：`/etc/resolv.conf`（NM 直写 vs resolvectl 软链，二态必居其一）  
  
## 交叉  
  
- 地址/路由/通达/端口/nftables → net-网络；无线硬件 → floor-底层不变/硬件/网络；enable 清单 → 本阶段/unit编排  
- 会话期托盘管理（plasma-nm）→ 07-用户会话阶段  
