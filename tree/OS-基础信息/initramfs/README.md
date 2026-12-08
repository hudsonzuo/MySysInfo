# initramfs  
  
路径：OS基础信息/initramfs  
定位：initramfs 的**静态形态与机制**（启动时序实况 → bootup-系统启动）  
来源：实测 DIR:/usr/lib/modules/6.18.38-gentoo-dist/, FILE:/proc/config.gz, TOOL:dracut --version, FILE:/etc/dracut.conf*, DIR:/usr/lib/dracut/modules.d/, DIR:/usr/lib/kernel/install.d/  
验证：2026-10-24（2026-10-25 复核）  
  
## 历史实测（快照，勿作现状）
> 原分区：本机形态（实测）
快照日期：2026-10-24
  
- **无独立 initramfs 文件**：/usr/lib/modules/6.18.38-gentoo-dist/ 下仅 vmlinuz + build/config 符号链接 + 模块元数据  
- initramfs 由 dracut 生成后直接进 UKI 的 .initrd 段（组装链 → 引导器/systemd-boot），运行期由 systemd-stub 交内核（→ [内核端/](内核端/)）  
- UKI 内嵌的好处：initramfs 可被安全启动整体校验（→ 引导器/systemd-boot/安全启动）  
  
## 历史实测（快照，勿作现状）
> 原分区：生产者：dracut（本机实测）
快照日期：2026-10-24
  
- 版本 **111**；配置：/etc/dracut.conf 全默认（零有效行）+ /etc/dracut.conf.d/uki（`uefi="yes"`，kernel_cmdline/签名键均注释——dracut 具备直出 UKI 能力但本机最终组装仍由 ukify 完成）  
- 模块库：/usr/lib/dracut/modules.d/ 共 **134** 个模块，按需组合；本机 ext4 单盘直挂，无需 LUKS/RAID/LVM 复杂模块集  
- 生成链（kernel-install 插件流水线内）：  
  `35-intel-microcode（微码 cpio 前置）→ 52-dracut（产 initramfs cpio）→ 60-ukify（并入 UKI）`  
- 再生成：`dracut --regenerate-all` 或重装内核走流水线  
- 检查与提取（工具已装：lsinitrd/objcopy/cpio）：  
  
| 动作 | 命令 |  
|---|---|  
| 看独立 initramfs 内容 | `lsinitrd <img>` |  
| 从 UKI 提取 .initrd 段 | `objcopy -O binary -j .initrd uki.efi initrd.img` |  
| 解包主体（不含 early） | `lsinitrd --unpack initrd.img` |  
| 单独解 early 微码段 | `lsinitrd --unpackearly initrd.img` |  
  
## 历史实测（快照，勿作现状）
> 原分区：解包实测（2026-10-25，本机 UKI 直接解剖）
快照日期：2026-10-25
  
- **.initrd 段拼接结构**（25.2MB）：early cpio（未压缩，intel 微码 kernel/x86/microcode/GenuineIntel.bin 227KB）+ zstd 压缩主体（dracut 产物）——内核先吃微码再解主体  
- dracut Arguments 实测：`--kernel-image … --no-uefi`——**conf.d/uki 的 uefi=yes 并未驱动 UKI 生成**，最终组装归 ukify（前述"dracut 具备直出能力但未用"的定性坐实）  
- 模块集 **24 个精选**（systemd 全家 + rootfs-block + kernel-modules + usrmount + shutdown + base…），无 LUKS/RAID——hostonly 式精简  
- 解包后 108MB；etc/ 连带本机 modprobe.d/nvidia.conf、udev 规则、machine-id 等一并入列  
  
## 子节点  
  
| 节点 | 职责 |  
|---|---|  
| [内核端/](内核端/) | 内核侧：cpio 解包为 rootfs、exec /init、内核配置开关、UEFI 交付协议 |  
| [用户端/](用户端/) | **面向 init system**：运行期行为（挂真实根、switch_root）与最终影响 |  
  
## 边界规则  
  
- UKI 组装流水线 → 引导器/systemd-boot  
- initramfs 期启动实况（时序/卡在哪）→ bootup-系统启动  
- dracut-shutdown.service（关机回炉）→ init系统/基础服务  
- cmdline 解析面 → init系统/1号进程/kernel_parameters  
