intent: 耗时, 原理  
alias: 固件阶段, 开机自检, 启动项, 上电阶段  
keys: POST, UEFI, efibootmgr, NVRAM, BootOrder, shim, TPM2, ESP, BIOS, Secure Boot  
route: 固件设置与主板静态参数→floor-底层不变/硬件/主板; 下一阶段引导程序→bootup-系统启动/02-bootloader阶段  
scope: 本节点回答：上电到交棒 bootloader 的全过程（UEFI/legacy 判定、NVRAM 启动项实测、Secure Boot 与 shim 链、进固件设置）  
not: 固件与主板静态参数（→ floor-底层不变/硬件/主板）；下一阶段引导程序（→ 02-bootloader阶段）  
