# 系统启动  
  
路径：系统启动  
定位：**动态数据**——按时间序的启动全过程各阶段（静态配置归 OS-基础信息）  
来源：实测 TOOL:bootctl, efibootmgr, systemctl, loginctl；FILE:/proc/cmdline, /etc/fstab  
验证：2026-10-25  
  
## 阶段时间线（按时间序，目录编号即顺序）  
  
1. [01-固件阶段/](01-固件阶段/) — 上电 → POST → NVRAM 启动项选择 → 交棒引导程序（UEFI/Secure Boot）  
2. [02-bootloader阶段/](02-bootloader阶段/) — shim → systemd-boot → UKI（内核+initramfs+cmdline 一体加载）  
3. [03-内核阶段/](03-内核阶段/) — 内核解压初始化、核心子系统建立、硬件驱起  
4. [04-initramfs阶段/](04-initramfs阶段/) — 早期用户空间，挂真实根后 switch_root（本机内嵌于 UKI）  
5. [05-init阶段/](05-init阶段/) — /sbin/init（systemd）：挂载、基础配置、内核模块、unit  
6. [06-login阶段/](06-login阶段/) — sddm 图形登录 / agetty 字符登录 / PAM / logind  
7. [07-用户会话阶段/](07-用户会话阶段/) — XDG 自启动、用户级 systemd、桌面会话子系统（音频/外设）  
  
## 历史实测（快照，勿作现状）
> 原分区：本次开机链条（2026-10-25 实测）
快照日期：2026-10-25
  
```  
上电 → UEFI 2.90 (AMI) → Boot0004 "Systemd-boot via Shim"（NVRAM 首项）  
     → shimx64.efi → systemd-boot 260.1 → UKI 39a471c9…-6.18.38-gentoo-dist.efi  
     → 内核 6.18.38-gentoo-dist（cmdline: quiet splash systemd.machine_id=…）  
     → systemd 260（graphical.target）→ sddm → PAM → Plasma X11（tty2 会话，plasmax11）  
```  
  
各阶段耗时（`systemd-analyze` 实测，总 37.5s）：  
  
| 阶段 | 耗时 |  
|---|---|  
| 固件 | **14.4s**（大头，POST/固件初始化） |  
| loader | 0.6s |  
| 内核 | 0.9s |  
| initrd | 1.9s |  
| userspace（init→graphical.target） | 19.8s |  
  
## 边界  
  
- 引导器/内核/initramfs/init系统 的**静态配置** → OS-基础信息  
- 固件版本、主板硬件参数 → floor-底层不变/硬件/主板  
- PAM 栈与账户细节 → pam-授权管理  
- 启动后的持续监控/日志/资源 → health-系统健康  
- 旧扁平结构归档于 trash/，有效内容已并入各阶段；trash/设备信息（/sys、/proc 运行态读数）归位待定（倾向并入 04）  
  
## 排查入口  
  
- 全程日志：`journalctl -b`（`-b -k` 看内核段）  
- 各阶段起止时间：`systemd-analyze`（firmware/loader/kernel-userspace 分段）  
- 本次启动耗时分解：`systemd-analyze blame` / `critical-chain`  
