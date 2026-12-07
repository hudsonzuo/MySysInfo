# initramfs 阶段  
  
路径：bootup-系统启动/04-initramfs阶段  
定位：早期用户空间——在真实根可用前，先以内存中的 rootfs 运行 /init，完成挂真根后 switch_root 交棒 1 号进程  
来源：实测 FILE:/efi/EFI/Linux/（UKI，读需 root）  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- **本机无独立 initramfs 文件**：内嵌于 UKI（`39a471c9…-6.18.38-gentoo-dist.efi`），由 dist-kernel ebuild 经 ukify 自动生成  
- 因此本阶段无独立文件形态，知识与静态构成一并记录于 OS-基础信息/initramfs（内核端/用户端）  
  
## 通用知识  
  
- **职责**：提供真根所在存储/加密栈的驱动与工具 → 解析 cmdline（root=/rootflags=/init=）→ 挂真根（可含 LUKS/RAID/LVM）→ `switch_root` 替换根文件系统 → exec 真正的 init  
- **形态**：cpio 归档（可 gzip/zstd 压缩），内核参数 `rdinit=` 可改其 /init  
- **生成工具族**：dracut（模块化，主流）、genkernel（Gentoo 传统）、mkinitcpio（Arch）、ukify（systemd，UKI 内嵌）  
- **失败模式**：`Kernel panic - not syncing: VFS: Unable to mount root fs`（缺驱动/root= 错）；紧急 Shell `rd.break=`/`break=`（dracut/genkernel）进内存环境排查  
- initramfs ≠ initrd：前者是 rootfs 直接运行（cpio），后者是块设备镜像挂载（历史方案）  
  
## 调查方法  
  
- 查看内容：`lsinitrd <file>`（dracut 系）；本机需先从 UKI 提取 sections（`ukify inspect` / objcopy）  
- 重建（Gentoo dist-kernel）：重装内核包或 `kernel-build` 触发 ukify  
- 早期用户空间日志：`journalctl -b`（dracut 可 `rd.debug` 落 /run/initramfs/）  
  
## 交叉  
  
- UKI 构成（内核端/用户端，静态）→ OS-基础信息/initramfs；生成工具 → OS-基础信息/内核/内核启动  
- 上一阶段 → 03-内核阶段；下一阶段 → 05-init阶段  
