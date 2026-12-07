# 固件阶段（阶段 0）  
  
路径：bootup-系统启动/01-固件阶段  
定位：上电 → 固件自检（POST）→ 按 NVRAM 启动项选出引导程序并交棒——bootloader 之前的全部过程  
来源：实测 TOOL:bootctl, efibootmgr；DIR:/sys/firmware/efi  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
| 项 | 值 |  
|---|---|  
| 固件 | UEFI 2.90（American Megatrends 5.32），x64 |  
| 启动模式 | UEFI（/sys/firmware/efi 存在，非 legacy BIOS） |  
| Secure Boot | **disabled** |  
| TPM2 | 无（Measured UKI: no） |  
| Boot into FW | supported（`systemctl reboot --firmware-setup` 可进设置） |  
  
NVRAM 启动项（efibootmgr -v）：  
  
- BootOrder：`0004,0001,0003,0005,0006,0000`，Timeout 2s  
- **BootCurrent = Boot0004 "Systemd-boot via Shim"**：`\EFI\systemd\shimx64.efi`（shim 链，尽管 Secure Boot 关闭）  
- Boot0003 "Linux Boot Manager"：`\EFI\systemd\systemd-bootx64.efi`（不经 shim 的直连备份项）  
- 其余：Boot0000 Windows Boot Manager、Boot0001 PXE IPv4（Realtek 2.5GBE）、Boot0005 UEFI OS、Boot0006（光驱等）  
  
## 通用知识  
  
- **POST**：上电自检（CPU/内存/基本设备），失败时蜂鸣码/诊断灯  
- **legacy BIOS vs UEFI**：16 位实模式 INT13 vs EFI 驱动 + ESP 分区（FAT32）+ .efi 程序；UEFI 可开 CSM 兼容旧系统  
- **NVRAM 启动项**：固件持久存储的 `BootXXXX` 条目 + BootOrder；`efibootmgr -c/-o/-b` 可增删排序；条目损坏时回退 `\EFI\BOOT\BOOTX64.EFI`  
- **Secure Boot**：PK→KEK→db/dbx 四级密钥验证 .efi 签名；发行版无 db 密钥时经 **shim**（微软签名）中转；mokutil 管理 MOK 列表  
- **固件时钟**：RTC 通常 UTC（本机 RTC=UTC，见 05-init阶段），双系统时区陷阱  
  
## 调查方法  
  
- `bootctl`（固件/Secure Boot/TPM2 一览）；`efibootmgr -v`（NVRAM 明细）  
- `ls /sys/firmware/efi`（区分 UEFI/legacy）；`dmesg | grep -i 'efi\|acpi'`  
- 进固件设置：开机热键（Del/F2）或 `systemctl reboot --firmware-setup`  
  
## 交叉  
  
- 固件版本、主板参数（静态）→ floor-底层不变/硬件/主板  
- shim/Secure Boot 配置细节（静态）→ OS-基础信息/引导器  
- 下一阶段 → 02-bootloader阶段  
