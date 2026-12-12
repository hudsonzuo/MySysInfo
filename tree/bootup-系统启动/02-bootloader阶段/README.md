# bootloader 阶段  
  
路径：bootup-系统启动/02-bootloader阶段  
定位：固件交棒后，引导程序定位并加载内核+initramfs（本机为 UKI 一体镜像），传 cmdline 后跳入内核  
来源：实测 TOOL:bootctl, efibootmgr；FILE:/proc/cmdline, /efi/loader/loader.conf（读需 root）  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 链条：shim（Boot0004）→ **systemd-boot 260.1**（`/efi/EFI/systemd/systemd-bootx64.efi`）→ UKI `39a471c9…-6.18.38-gentoo-dist.efi`  
- 启动项由 systemd-boot **自动生成**（UKI Type#2，置于 `/efi/EFI/Linux/`），无手写条目  
- cmdline（/proc/cmdline 实测）：`quiet splash systemd.machine_id=39a471c950e644189bad01baa95c514b`  
- loader.conf：`/efi/loader/loader.conf`（menu timeout 等，读取需 root）  
- bootctl 实测能力：Boot counting / Menu timeout / Random seed 传递 / Type#2 支持等  
- grub 本机残留未用：`/boot/grub/grub.cfg`、`/etc/default/grub`  
  
## 通用知识  
  
- **引导程序职责**：文件系统驱动（读 ESP）→ 定位内核+initramfs → 装入内存 → 传 cmdline → 跳转入口  
- **UKI**（Unified Kernel Image）= vmlinuz + initramfs + cmdline + .uname 等 sections 的 PE 合体，由 `ukify` 或 dist-kernel ebuild 自动生成；三大收益：单文件管理、Type#2 自动菜单项、为 measured boot 做准备  
- **条目类型**：Type#1（手写 loader.conf 条目）/ Type#2（UKI 自动）/ Type#3（特殊 prepare）  
- 常见引导器族谱：GRUB2（通用）、systemd-boot（轻量+UEFI 原生）、gummiboot（前身）、EFISTUB（内核自引导）  
- Boot counting / retry：条目名 `+N` 后缀启动失败自动回退  
  
## 调查方法  
  
- `bootctl`（当前引导器身份+能力）；`bootctl list`（枚举条目，本机需 root）  
- `/proc/cmdline`（内核实际收到的命令行）  
- 编辑默认项/timeout：`/efi/loader/loader.conf` + 各条目 drop-in  
  
## 交叉  
  
- systemd-boot 配置、Secure Boot/shim 细节（静态）→ OS-基础信息/引导器  
- 上一阶段 → 01-固件阶段；下一阶段 → 03-内核阶段（UKI 内含 initramfs，实际执行见 04）  
