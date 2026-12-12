# OS 基础信息  
  
路径：OS基础信息  
来源：实测 TOOL:hostname
定位：**静态配置数据**——当前 OS 安装实例的稳定特征（动态运行数据 → bootup-系统启动）  
  
## 子节点  
  
- [引导器/](引导器/) — systemd-boot/UKI/安全启动/shim/grub  
- [内核/](内核/) — 内核配置、内置功能、配置变量、内核模块、内核启动、本机驱动、性能优化、安全  
- [initramfs/](initramfs/) — 内嵌 UKI（内核端/用户端）  
- [init系统/](init系统/) — systemd（1号进程/服务接口/基础服务/运行级别）  
- [包管理/](包管理/) — ebuild/portage（world/USE/掩码许可/ebuild/eclass/binpkgs）  
  
- [系统时间/](系统时间/) — 三钟/时区/NTP 对时状态  
- [文档资源/](文档资源/) — man 页体系/whatis 索引/包文档目录  

## 历史实测（快照，勿作现状）
> 原分区：实测概要（2026-10-24）
快照日期：2026-10-24
  
| 项 | 值 |  
|---|---|  
| 引导器 | systemd-boot 260.1（ESP=/dev/sda1→/efi），UEFI 直接链 UKI |  
| Secure Boot | **disabled**（固件 AMI 1005 未配置，无 TPM2） |  
| 内核 | 6.18.38-gentoo-dist（PREEMPT_DYNAMIC、HZ_300、模块签名强制、加固全开） |  
| initramfs | 无独立文件，内嵌于 UKI 镜像 |  
| init | systemd 260（+PAM -AUDIT -SELINUX -TPM2），default=graphical.target |  
| 包管理 | portage/ebuild，profile=amd64/23.0/desktop/plasma/systemd |  
