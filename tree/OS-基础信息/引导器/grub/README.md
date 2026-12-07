# grub（残留安装）  
  
路径：OS基础信息/引导器/grub  
来源：实测 DIR:/boot/grub, DIR:/usr/lib/kernel/install.d/  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- /boot/grub/：grub.cfg（9006B，0600 root-only，2026-07-20）+ grub.cfg~ 备份 + themes/ 三主题（gentoo_frosted/glass/minimalist）  
- **不是当前引导器**（UEFI BootOrder 走 systemd-boot），属 7 月初装系统时期的残留  
- 但 **91-grub-mkconfig.install 在流水线中** → 每次换内核 grub.cfg 仍同步更新（双轨），随时可切回  
- grub.cfg 条目实测为**链式加载同一 UKI**（root_probe：menuentry '… with UKI …-6.18.38-gentoo-dist.efi'）——grub 不另装内核，与 systemd-boot 共享 ESP 产物（组装链 → [systemd-boot/](../systemd-boot/)）  
  
## 通用知识（grub 体系）  
  
- 配置：FILE:/etc/default/grub（GRUB_CMDLINE_LINUX 等）+ DIR:/etc/grub.d/（脚本模板）  
- 生成：TOOL:grub-mkconfig -o /boot/grub/grub.cfg；条目 = `menuentry`  
- 安装到 ESP：grub-install --target=x86_64-efi --efi-directory=/efi  
- 判定"调查开机启动项"：grub 看 grub.cfg；systemd-boot 用 bootctl（本机走后者）  
  
## 子节点  
  
- [安全启动/](安全启动/) — shim→grub 链、MOK/sbat 机制（通用知识，本机未用）  
  
## 可选清理（待办）  
  
- 若确认不再用 grub：移除 91-grub-mkconfig 联动 + emerge -C grub（省去 /boot 维护）  
