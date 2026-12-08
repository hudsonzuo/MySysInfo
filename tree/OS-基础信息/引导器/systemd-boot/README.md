# systemd-boot  
  
路径：OS基础信息/引导器/systemd-boot  
来源：实测 TOOL:bootctl status/list, efibootmgr, FILE:/etc/kernel/*, DIR:/usr/lib/kernel/install.d/  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- 版本 260.1，位于 ESP（/dev/sda1→/efi，PARTUUID 1a286dd6-…）`/efi/EFI/systemd/systemd-bootx64.efi`  
- **BootOrder 全景**（efibootmgr）：  
  
| 项 | 内容 | 说明 |  
|---|---|---|  
| **0004** | Systemd-boot **via Shim**（shimx64.efi） | 当前启动项，首位 |  
| 0003 | Linux Boot Manager（直连 systemd-boot） | 无 shim 备用路径 |  
| 0005 | UEFI OS（/EFI/BOOT/BOOTX64.EFI） | 可移动介质回退 |  
| 0000 | Windows Boot Manager | 残留（BCD 对象 GUID 指向某 Windows 安装） |  
| 0001 | UEFI: PXE IPv4 Realtek | 网卡 PXE |  
| 0006 | UEFI: Kingston DTR30G2 PMAP | U盘（macOS 安装盘 EFI） |  
  
- 功能面（bootctl）：启动计数、菜单超时控制、@saved、UKI Type#2 自动条目、随机种子传递、SHIM 协议保留等  
- 固件层实测（efibootmgr 全量输出 2026-10-25）：**Timeout=2s**；BootOrder=0004,0001,0003,0005,0006,0000；**Boot0004 可选数据段 = `\EFI\systemd\systemd-bootx64.efi`**——shim 验签后加载的目标即 systemd-boot 本体（链条钉死）  
- loader.conf（root_probe 实测）：**全部注释**（#timeout 3、#console-mode keep）→ 全默认行为，无菜单直进默认条目  
- bootctl list 实测：3 个条目——两个 UKI（见下"UKI 组装链"）+ auto-reboot-to-firmware-setup  
  
## UKI 组装链（本机，gentoo installkernel 体系）  
  
UKI = 内核+initramfs+微码+cmdline 打包为单一 .efi，由 systemd-stub 加载。本机 UEFI 直接链 UKI（Type#2 自动条目）。  
  
- FILE:/usr/lib/kernel/install.conf（sys-kernel/installkernel 管理）：  
  `layout=uki`、`initrd_generator=dracut`、`uki_generator=ukify`  
- 插件流水线（/usr/lib/kernel/install.d/）：  
  35-intel-microcode → 50-depmod → 52-dracut（生成 initramfs）→ 60-ukify（打包）→ 85-check-diskspace → 90-uki-copy（拷入 ESP）→ **91-grub-mkconfig（grub.cfg 双轨同步，见 grub/）**  
- 产物：`/efi/EFI/Linux/<token>-<kver>.efi`  
- **本机 UKI PE 段实测**（objdump，47.9M）：`.sbat`（撤销代际元数据）/ `.osrel`(227B) / `.cmdline`(66B) / `.uname`(19B) / `.linux`(22.2M) / `.initrd`(25.2M)——`.cmdline` 逐字 = /proc/cmdline（段级实锤）  
- **ESP 内现存两个 UKI**（root_probe）：`39a471c9…-6.18.38.efi`（48M，default+selected，7-20）与 **`gentoo-6.18.38.efi`（76M，7-19，旧 token，冗余可清理）**——entry token 曾用 gentoo 后改 machine_id  
- FILE:/etc/kernel/cmdline：`# quiet splash`  
  **cmdline 之谜已解**（bootctl list options 与 /proc/cmdline 逐字吻合）：该文件内容被**逐字**打进 UKI 的 .cmdline 段——`#` 不是注释符而是字面参数（内核忽略未知参数，无害但不规范）。改参数应去掉 # 或写全  
- FILE:/etc/kernel/uki.conf：SecureBootPrivateKey/Certificate **均注释** → UKI 未签名；但 make.conf 已设 SECUREBOOT_SIGN_*（实际签名待核，见 安全启动/）  
  
## 通用知识  
  
- 管理：TOOL:bootctl {status,list,install,update}；条目目录 /efi/loader/entries/*.conf（Type#1 手写条目）  
- UKI 放 /efi/EFI/Linux/ 即自动成 Type#2 条目（本机模式）  
- 提取内嵌 initramfs：`objcopy -O binary -j .initrd uki.efi initrd.img`，再 cpio 解包（TOOL:objcopy/cpio 均已装）  
- ukify 亦可独立使用；systemd-stub 支持加载时校验（配合 Secure Boot，见 安全启动/）  
- 换内核 = emerge 新 gentoo-kernel → kernel-install 自动走上面流水线  
- 系统内重启进固件：`systemctl reboot --firmware-setup`  
  
## 子节点  
  
- [安全启动/](安全启动/) — 本机状态、四密钥原理、sbctl 开启路径、shim 转发 vs 原生 db、签名对象清单  
