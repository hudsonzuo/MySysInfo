# 内核端（initramfs 的内核机制）  
  
路径：OS基础信息/initramfs/内核端  
来源：实测 FILE:/proc/config.gz（CONFIG_*）；通用知识  
验证：2026-10-25  
  
内核怎么**装载并消化** initramfs——与谁生成它（dracut，→ [../README](../README)）无关的固定机制。  
  
## 装载流程  
  
```  
UKI(.efi) ──systemd-stub──→ 内核 vmlinuz + initrd（.initrd 段）  
内核解压自解 → rootfs(tmpfs) 解包 cpio → 得到第一个 / → exec /init  
```  
  
- initramfs 不是"盘"：cpio 归档解包进内核 tmpfs rootfs，即为初始根文件系统  
- 术语：initrd（历史=块设备映像，需 RAM 盘驱动）vs initramfs（cpio，现代形态）——今说 initrd 实指 initramfs  
- exec /init 后控制权移交用户态（本机 = dracut 的 init → switch_root → systemd，见 用户端/ 与 init系统/1号进程）  
  
## 历史实测（快照，勿作现状）
> 原分区：本机内核配置实测（/proc/config.gz）
快照日期：2026-10-25
  
| 配置 | 值 | 意义 |  
|---|---|---|  
| CONFIG_BLK_DEV_INITRD | y | 支持外置 initramfs（本机路线的前提） |  
| CONFIG_INITRAMFS_SOURCE | ""（空） | **无编译期内建 initramfs**——完全依赖外置交付 |  
| CONFIG_RD_GZIP / RD_LZ4 / RD_ZSTD | y | 可解压的 cpio 压缩格式族（zstd 现为默认） |  
  
- 微码先行：.initrd 段第一个归档是**未压缩 early cpio**（本机 GenuineIntel.bin 227KB），内核极早期加载应用微码后才解主体（解包实证 → ../README）  
  
## 交付协议（UEFI 路线）  
  
- 传统：bootloader 按老式 initrd 协议放内存；UEFI 下走 LINUX_EFI_INITRD_MEDIA_GUID（LoadFile2），绕开 initrd 的地址/大小限制  
- 本机 systemd-stub 即走 EFI 协议从 UKI .initrd 段交付（→ 引导器/systemd-boot）  
  
## cmdline 交互  
  
- `root=`：内核记录、dracut 消费（挂真实根）——双消费参数（→ init系统/1号进程/kernel_parameters）  
- `rd.*`：仅 initramfs 期有效（dracut 生态），switch_root 后失效  
