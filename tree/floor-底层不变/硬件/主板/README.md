# 主板  
  
路径：底层不变/硬件/主板  
来源：实测 FILE:/sys/class/dmi/id/*  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 项 | 值 |  
|---|---|  
| 板厂 | Colorful（七彩虹） |  
| 型号 | BATTLE-AX B760M-PLUS WIFI，**PCB 版本 V21**（lshw root） |  
| 芯片组 | Intel B760（支持 12/13/14 代 Core），SMBIOS 3.6.0 |  
| 机箱类型 | desktop（DMI） |  
| RTC | 硬件时钟，内核按 UTC 读写（/etc/adjtime 第三行=UTC；timedatectl: RTC in local TZ: no）；TOOL:hwclock 读写，/etc/adjtime 记漂移校准（本机 drift=0） |  
  
## 子节点  
  
- [固件.md](固件.md) — 主板 UEFI/BIOS、TPM、安全启动联动  
  
## 工具  
  
FILE:`/sys/class/dmi/id/{board_vendor,board_name}`；TOOL:`dmidecode`（root）  
