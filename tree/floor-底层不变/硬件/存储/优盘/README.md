# 优盘  
  
路径：底层不变/硬件/存储/优盘  
来源：实测 TOOL:lsusb, lsblk  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-24
再验证命令：lsblk
再验证命令：lsusb

- 快照当时 sdc：Kingston **DTR30G2**，14.7G，固件/主控 **PMAP**，序列号 0B001C81FB31（USB 0951:16a2，挂 Genesys Hub 下 1-4.4）
- 快照当时 GPT 卷布局（lshw root）：sdc1 Gap0 253K / sdc2 EFI FAT12 "EFI boot partition" / sdc3 **HFS+ 3765M**（macOS 安装介质特征，2025-02 由 liso 写入）/ sdc4 Gap1 299K
- 即：macOS 安装 U盘（ISO 混合刻录形态），非普通存储盘
- U盘主控固件无用户侧更新路径
  
## 通用知识  
  
- 重新用做普通存储：wipe 后 mkfs；写镜像用 dd/cp（块设备直写）  
- 挂载策略联动 bootup/外设（udisks2+polkit）  
