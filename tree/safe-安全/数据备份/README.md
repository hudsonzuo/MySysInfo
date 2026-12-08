# 数据备份  
  
路径：safe-安全/数据备份  
定位：最后的防线——分层策略、borg 落地 SOP、恢复演练（未演练的备份 ≈ 没有备份）  
来源：实测 TOOL:findmnt；FILE:SMART 结论（floor/硬件/存储/硬盘）  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-26
再验证命令：findmnt /mnt/backup
再验证命令：lsblk

- 快照当时：无专用备份工具；sdb1（466G）闲置未挂载 = 目标盘候选
- 快照当时 3-2-1 现状：仅 1 份（本盘）

## 稳定约束（硬件属性，随 sdb 存续）

- ⚠ sdb 为高龄二手盘（12636h、load-cycle 184 万）→ 只适**二级副本**，绝非唯一
  
## 备什么——价值判定规则  
  
| 判定 | 内容 | 节奏 |  
|---|---|---|  
| 必备（丢了无法重建） | /etc、$HOME 文档/项目、portage 配置（make.conf、package.*）、密钥与密码库 | 每日 |  
| 可选（重建成本高） | ~/.config、浏览器配置 | 每周 |  
| 不备（可重建/可重装） | /var/cache（distfiles 等）、系统盘本体、~/.cache | — |  
  
## 落地 SOP（borg，照序执行）  
  
```  
# 0 目标盘就位（手动挂载验证，稳定后再议入 fstab）  
sudo mkdir -p /mnt/backup && sudo mount /dev/sdb1 /mnt/backup  
sudo chown aing /mnt/backup/backup-borg  
  
# 1 安装与初始化  
emerge app-backup/borgbackup  
borg init -e repokey /mnt/backup/backup-borg  
  
# 2 首次全量  
borg create --stats --progress \  
  /mnt/backup/backup-borg::'{hostname}-{now}' \  
  /etc /home/aing /var/db/repos  
  
# 3 每日增量（timer 或 cron；保留策略：7 日 + 4 周 + 6 月）  
borg create /mnt/backup/backup-borg::'{hostname}-{now}' /etc /home/aing  
borg prune --keep-daily=7 --keep-weekly=4 --keep-monthly=6 /mnt/backup/backup-borg  
```  
  
## 恢复演练 SOP（每季真做一次，两分支）  
  
```  
# A 单文件回滚（最常用）  
borg list /mnt/backup/backup-borg                 # 选快照  
borg extract --dry-run /mnt/backup/backup-borg::zhentu-2026-… /etc/fstab  
borg extract /mnt/backup/backup-borg::<快照> /etc/fstab   # 在 /tmp 先落地比对  
  
# B 整机视角演练（不动真机）  
borg mount /mnt/backup/backup-borg /tmp/restore   # 挂载后浏览任意时点  
umount /tmp/restore  
```  
  
## 3-2-1 补齐路径（按优先级）  
  
1. sdb 第二份（本 SOP）——但同机同电源，防火防盗弱  
2. **异地/离线一份**：外置盘每月冷备，或 borg 到远程（若备网络目标，走 ssh → net-网络）  
3. 密码/密钥另存（密码库 + 纸质应急）——**仓库密钥丢失=全部备份报废**，repokey 模式密钥在仓库配置里，务必另导出 `borg key export`  
  
## 交叉  
  
- sdb 健康巡检 → health/存储维护；挂载决策 → bootup/05-init阶段/分区挂载；磁盘水位 → health/磁盘空间  
