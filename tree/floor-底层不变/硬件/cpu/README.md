# cpu  
  
路径：底层不变/硬件/cpu  
来源：实测 TOOL:lscpu  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 项 | 值 |  
|---|---|  
| 型号 | Intel Core i5-14400F（Raptor Lake Refresh，家族6 型号191 步进2） |  
| 拓扑 | 1座 10核 16线程（P+E 混合架构） |  
| 频率 | 800MHz ~ 4700MHz（当前 scaling 66%） |  
| 虚拟化 | VT-x |  
| 地址 | 39bit 物理 / 48bit 虚拟 |  
| 特性要点 | avx2、avx_vnni、aes、sha_ni、gfni（编译器 -march=native 依据） |  
| 缓存（lshw root） | P核组：L1d 288K/L1i 192K/L2 7.5M；E核组：L1d 128K/L1i 256K/L2 2M；L3 20M 共享 |  
| 其他 | 封装 U3E1，微码 62，基频 100MHz，DMI 电源×3 条 32768mWh 为假数据（桌面无电池） |  
  
## 关联  
  
- 内核调度/节能：OS-基础信息/内核  
- 编译优化：make.conf `-march=native -O2`、CPU_FLAGS_X86（OS-基础信息/包管理）  
  
## 子节点（待深化）  
  
- P/E 核调度策略、频率调节器（cpupower）  
  
## 工具  
  
TOOL:`lscpu`、`grep model /proc/cpuinfo`  

## 传感器与风扇

- TOOL:`sensors`（lm_sensors；温度/风扇转速一览）
- TOOL:`cat /proc/acpi/thermal_zone/*/temp`

