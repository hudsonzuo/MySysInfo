intent: 版本, 状态  
alias: 主板固件, bios版本, 固件升级  
keys: UEFI, BIOS, AMI, 1005, TPM2, firmware-setup, bios_version, EFI  
route: 启动项与 NVRAM→bootup-系统启动/01-固件阶段; Secure Boot 四密钥→OS-基础信息/引导器/systemd-boot/安全启动; 硬盘固件/U盘等外设固件→floor-底层不变/硬件/存储  
scope: 本节点回答：主板 UEFI 固件（厂商/版本/TPM2 有无/Secure Boot 联动实测、升级途径与进设置方法）  
not: 启动项与 NVRAM（→ bootup-系统启动/01-固件阶段）；Secure Boot 四密钥（→ OS-基础信息/引导器/systemd-boot/安全启动）；硬盘/U盘等外设固件（→ 同目录/../存储）  
