# 存储维护  
  
路径：health-系统健康/存储维护  
定位：存储设备的日常维护操作面——文件系统检查、SMART、扩容（挂载静态 → bootup/05-init阶段/分区挂载；硬件本体 → floor-底层不变/硬件/存储）  
来源：实测 TOOL:command -v 工具面扫描；TOOL:smartctl  
验证：2026-10-25  
  
## 工具面实测  
  
| 工具类 | 状态 | 说明 |  
|---|---|---|  
| ext4 套件（mkfs/fsck/e2fsck） | ✓ | e2fsprogs 已装 |  
| smartctl | ✓ | smartmontools 已装，可查 sda/sdb |  
| ACL（getfacl/setfacl） | ✓ | → pam-授权管理/权限模型/ACL |  
| swap 工具 | ✓ | 当前 8G swap 在 sda2 |  
| LVM / mdadm / btrfs / quota | ✗ | 本机纯 GPT 分区 + ext4，**无卷管理/软RAID/配额** |  
  
## 维护场景（通用知识）  
  
- **fsck**：需卸载或救援模式；ext4 有 journal 自恢复（日常损坏少见）  
- **扩容路径**：分区扩 → `resize2fs`；或启用闲置 sdb1（466G，先 mkdir + mount，再决定是否入 fstab——→ bootup/05-init阶段/分区挂载）  
- **SMART**：`smartctl -a /dev/sda`；sdb 为高龄二手盘（floor/硬件/存储/硬盘 记有结论），**定期查**  
- swap 重建：mkswap + swapon；swapfile 亦是方案  
  
## 巡检节奏建议  
  
- SMART：月度（sdb 加密频次）；水位：周度（→ 磁盘空间/）  
- 归入 [健康巡检/](../健康巡检/) 的定期清单  
  
## 判定示例  
  
- "磁盘快坏了？" → 本节点 SMART + 磁盘空间/；"怎么加存储" → 本节点（工具未装先 emerge → pkg/检索/）  
