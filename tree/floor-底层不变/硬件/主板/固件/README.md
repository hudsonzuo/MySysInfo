# 固件（主板 UEFI）  
  
路径：底层不变/硬件/主板/固件  
来源：实测 TOOL:bootctl status, FILE:/sys/class/dmi/id/bios_*  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 项 | 值 |  
|---|---|  
| 固件厂商 | American Megatrends International, LLC. |  
| 版本 | 1005 |  
| 规范 | UEFI 2.90，x64 |  
| TPM2 | **无**（bootctl: TPM2 Support: no；Measured UKI: no） |  
| Secure Boot | **disabled**（联动 02-OS基础信息/引导器） |  
| Boot into FW | supported（`systemctl reboot --firmware-setup` 可进固件设置） |  
  
## 通用知识  
  
- 固件升级：厂商 Windows 工具或 UEFI 内置刷新工具  
- 四密钥体系 PK/KEK/db/dbx 管理见 02/引导器（安全启动）  
- 固件芯片经 SPI flash 控制器（00:1f.5）连接，lshw 可见  
- 本节点=**主板固件**；硬盘/U盘/网卡等外设固件各自独立（盘固件见 ../存储/硬盘/）  
