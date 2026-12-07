# 内核启动  
  
路径：OS基础信息/内核/内核启动  
来源：实测 FILE:/proc/cmdline  
验证：2026-10-24  
  
内核被加载后的自身启动形态（加载链见 bootup/bootloader阶段）。  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- cmdline：`quiet splash systemd.machine_id=39a471c9…`（安静模式+横幅+machine_id 直传）  
- 抢占模型：PREEMPT_DYNAMIC=y（启动时可调，默认 full）  
- 时钟节拍 HZ_300；EFI_STUB=y（本机以上位形态 UKI 使用，见 OS/引导器）  
- initramfs 内嵌于 UKI，移交逻辑见 OS/initramfs；/sbin/init=systemd 见 OS/init系统  
  
## 通用知识  
  
- 常用 cmdline 参数：loglevel、debug、root=、init=、module.force_load、mitigations=off  
- 查看生效参数：`cat /proc/cmdline`、`dmesg | grep -i 'command line'`  
- 修改入口：UKI 场景改 ukify 配置或 loader 条目，非直接改 grub.cfg  
