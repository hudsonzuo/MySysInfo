# 分区挂载  
  
路径：bootup-系统启动/05-init阶段/分区挂载  
定位：init 早期按 fstab 建立 /、/efi、swap 等基础挂载（启动后才挂的业务数据盘、移动介质归 health-系统健康/存储维护 与 07-用户会话/外设）  
来源：实测 FILE:/etc/fstab；TOOL:findmnt, lsblk, swapon  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
### fstab（/etc/fstab，**用 /dev/sdX 设备名而非 UUID，盘序变化有风险**）  
  
```  
/dev/sda1  /efi   vfat  uid=0,gid=0,fmask=0077,dmask=0077  0 2  
/dev/sda2  none   swap  sw                             0 0  
/dev/sda3  /      ext4  defaults,noatime               0 1  
```  
  
### 实际挂载态（findmnt / lsblk / swapon）  
  
| 挂载点 | 设备 | 实际选项 | 备注 |  
|---|---|---|---|  
| / | /dev/sda3 ext4 | rw,noatime | 已用 68%，剩 55.7G |  
| /efi | /dev/sda1 vfat | rw,fmask/dmask=0077 | UUID=CA89-3F2F，剩 901M |  
| [SWAP] | /dev/sda2 | prio -2 | 8G，0B 已用 |  
  
- **sdb1**（466G，ext4，label=rabbit）不在 fstab → 未挂载（数据盘按需手动挂）  
- sdc 仍是 gentoo livegui 安装 U盘（iso9660），插着未用，可拔  
  
## 通用知识  
  
- **fstab 六字段**：设备/挂载点/类型/选项/dump/fsck顺序（`/`=1 优先自检，其他=2，swap=0）  
- **systemd 接管**：systemd-fstab-generator 把 fstab 条目转成 `.mount`/`.swap` unit；`x-systemd.automount` 可按需挂载  
- `mount -a`（重放 fstab）；改 fstab 后 `systemctl daemon-reload`  
- 设备标识：UUID/LABEL/PARTUUID 比 sdX 稳（本机现状是反例）  
  
## 调查方法  
  
- `findmnt`（实际挂载树）、`lsblk -f`（分区/文件系统/UUID 全景）、`swapon --show`  
- `systemctl list-units --type=mount,swap`；`journalctl -b -u *.mount`  
  
## 子节点规划（待建）  
  
- mount参数/ — noatime、fmask/dmask、x-systemd.* 专述  
  
## 交叉  
  
- 分区/文件系统布局（静态）→ floor-底层不变/硬件/存储；磁盘健康 → health-系统健康  
