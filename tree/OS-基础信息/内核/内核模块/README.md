# 内核模块  
  
路径：OS基础信息/内核/内核模块  
来源：实测 FILE:/proc/config.gz（=m 共 **4716** 项）  
验证：2026-10-24  
  
内核**配置了哪些模块**（=m 清单），按功能类型梳理。  
（签名强制、加载机制等见下"机制"；开机编排归 bootup/init阶段）  
  
## 模块清单（按功能类型）  
  
### 文件系统（=m）  
  
| 类 | 模块 |  
|---|---|  
| 本机实用 | **ntfs3**、**hfsplus**、**vfat/fat/exfat**、**iso9660**、**udf**、f2fs（zstd/lz4 压缩） |  
| 网络文件系统 | nfs、cifs/smbfs、ceph、9p、afs |  
| 组合/叠加 | fuse、**overlay**、virtio_fs、ecryptfs |  
| 遗留/嵌入式 | jfs、nilfs2、zonefs、erofs、jffs2、ubifs、minix、romfs、ufs、affs、befs、hfs、gfs2、ocfs2、orangefs、coda |  
  
### 存储与块设备（=m）  
  
- 回环：loop；软 RAID：md-linear/0/1/10/456  
- device-mapper 全家：**dm-crypt**、dm-snapshot、dm-thin、dm-cache、dm-verity、dm-integrity、dm-multipath、dm-vdo 等  
  
### 虚拟化（=m）  
  
- **KVM=m + KVM_INTEL=m**（VT-x；含 TDX 支持）+ kvm_amd  
- virtio：net、balloon、mem、input、mmio、vdpa（blk/pci/console 为 =y）  
- vhost：net、scsi、vsock、vdpa  
  
### 网络（=m）  
  
- 有线网卡驱动：**r8169 + realtek PHY**（本机 enp2s0，依赖链 r8169→realtek；R8169_LEDS=y）  
- **wireguard**；bridge+ebtables 全家；bonding、macvlan、vxlan、tun、veth  
- IPsec：inet-ah/esp/ipcomp（+offload）  
- **nf_tables 全家**（inet/ipv4/ipv6/arp/bridge + nft 系列 core 模块）  
  
### 音频（SND_* =m 共 559 个）  
  
- 本机链：snd_sof_*（SOF 平台）、snd_hda_intel/codec（realtek/hdmi）  
- 其余覆盖 USB 音频、ALSA seq、各类编解码器等  
  
### USB（=m 223 个）  
  
- 本机链：usb-storage、uas、usbhid、btusb  
- 其余：串口、网卡、视频、gadget 等  
  
### HID（=m 120 个）  
  
- usbhid、hid-generic + 各专用设备（本机已加载 hid_magicmouse/hid_ntrig 为自动探测）  
  
### 蓝牙（=m 30 个）  
  
- btusb/btintel/btmtk…、rfcomm、bnep、hidp  
  
### 无线  
  
- iwlwifi（本机 CNVi）、mac80211、cfg80211  
  
## 历史实测（快照，勿作现状）
> 原分区：本机已加载快照
快照日期：2026-10-24
  
124 个（lsmod），主要 = nvidia（树外）+ 上表"本机链"项；完整动态清单归 03。  
  
## 机制备注  
  
- 签名强制：MODULE_SIG_FORCE=y（SHA512）→ 上表模块均带构建签名；树外模块（nvidia）经 gentoo modules-sign 重签  
- 依赖：modules.dep（depmod 重算）；按需加载：udev/kmod + modprobe.d

## 调查方法

- `lsmod`
- `modinfo <模块名>`
- `cat /proc/modules`
