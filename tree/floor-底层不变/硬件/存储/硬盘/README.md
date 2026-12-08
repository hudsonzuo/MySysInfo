# 硬盘  
  
路径：底层不变/硬件/存储/硬盘  
来源：实测 TOOL:lsblk, FILE:/sys/block/*/device/{model,rev}  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 盘 | 型号 | 固件 | 序列号 | 容量 | 布局 |  
|---|---|---|---|---|---|  
| sda | KINGSTON SUV400S37**240**G（SSD，**M.2 形态 SATA 盘**，系统盘，@ata5 6G） | 0C3J96R9 | 50026B7769029DC5 | 223.6G | sda1 /efi(vfat) + sda2 swap 8G + sda3 / (ext4，2026-07-19 建) |  
| sdb | Hitachi HTS545050A7E380（2.5" HDD 5400rpm，数据盘，@ata8 3G） | GG2OA6C0 | TE85313R0SPM2K | 465.8G | sdb1 ext4 **label=rabbit**（历史经 /run/media 自动挂载，现未挂载） |  
  
### SMART 快照（root_smart 存档，2026-10-24）  
  
| 指标 | sda（SSD） | sdb（HDD） |  
|---|---|---|  
| 总体 | **PASSED** | **PASSED** |  
| 通电 | 1119 小时 / 158 次 | **12636 小时**（约526天）/ 2020 次 |  
| 磨损 | 剩余寿命 99%、重映射 0、待定 0 | Load_Cycle **184万次**（老化明显）、重映射 0 |  
| 写入 | 主机写 1657G / 读 1815G | — |  
| 异常 | **19 次异常掉电**（attr 174） | 1 次历史 ATA 错误（5922h 时）、65 次断电磁头回收 |  
| 温度 | 24°C（峰值47） | 22°C |  
  
**结论**：sda 健康；sdb 为**高龄二手盘**，只适非关键数据/备份中转，重要数据勿单独存放（联动 safe/数据备份）  
  
### 固件（盘内嵌入式软件）  
  
- 每块盘都是带固件的嵌入式系统：SSD 的 FTL 地址翻译/磨损均衡/坏块映射、HDD 伺服/映射表、SMART 上报，均由盘内固件执行  
- 更新途径：厂方工具（Kingston SSD Manager 等多为 Windows）或 **fwupd**（部分型号）；smartctl 只查询不刷写  
- 与主板固件（UEFI）相互独立；smartctl -i 显示固件版本需 root  
  
## 健康监测  
  
- TOOL:`smartctl -a /dev/sdX`（root）；原始存档：[root_smart](root_smart)（2026-10-24），下次对比用  
