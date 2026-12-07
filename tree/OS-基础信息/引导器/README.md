# 引导器  
  
路径：OS基础信息/引导器  
定位：静态配置（引导过程的动态视角 → bootup/bootloader阶段）  
来源：实测 TOOL:bootctl, efibootmgr, FILE:/etc/kernel/*, DIR:/usr/lib/kernel/install.d/  
验证：2026-10-24  
  
## 子节点  
  
- [systemd-boot/](systemd-boot/) — 本机引导器、BootOrder 分析、**UKI 组装链**（kernel-install+dracut+ukify）；含 [安全启动/](systemd-boot/安全启动/)：本机状态、四密钥原理、sbctl 开启三步、shim 转发 vs 原生 db  
- [grub/](grub/) — 残留安装与双轨更新（条目链式加载同一 UKI）；含 [安全启动/](grub/安全启动/)：shim→grub 链、MOK/sbat/BootHole  
  
## 历史实测（快照，勿作现状）
> 原分区：本机启动链条（实测）
快照日期：2026-10-24
  
```  
UEFI(AMI 1005)  
 └─ Boot0004 "Systemd-boot via Shim" → /efi/EFI/systemd/shimx64.efi   ← 当前（BootOrder 首位）  
     └─ systemd-bootx64.efi (260.1)  
         └─ /efi/EFI/Linux/39a471c9…-6.18.38-gentoo-dist.efi  ← UKI（systemd-stub 260.1）  
             └─ 内核 + initramfs(dracut) + intel微码 + cmdline 一体  
```  
  
- EFI 变量区共 101 项（含 PK/KEK/db/SecureBoot，值需 root 读）  
- 我们不把 EFI stub 视为引导器；UKI 是 EFI stub 的升级形态  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- [root_probe](root_probe)：2026-10-24 root 实测（loader.conf、EFI/Linux 清单、bootctl list、grub.cfg 条目）  
