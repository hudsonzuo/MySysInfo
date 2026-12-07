# 磁盘空间  
  
路径：health-系统健康/磁盘空间  
定位：分区水位监测与占用分层定位（分区/挂载静态 → bootup/05-init阶段/分区挂载；文件→包反查 → pkg-软件信息/大小与归属）  
来源：实测 TOOL:df, du, journalctl --disk-usage  
验证：2026-10-25  
  
## 分层定位法  
  
```  
df -h                                  # 总体水位  
df -i -h                               # inode 水位（文件数耗尽而空间未满的场景）  
du -sh /var/{log,cache} $HOME/.cache   # 局部调查  
du -sh /var/tmp /tmp                   # portage 编译临时区（PORTAGE_TMPDIR=/var/tmp）  
journalctl --disk-usage                # journal 专项  
du 大目录后 qfile <file> 反查归属       # → pkg/大小与归属  
```  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
| 位置 | 用量 | 备注 |  
|---|---|---|  
| /（sda3, 211G） | 144G（**73%**） | ⚠ 趋势需关注 |  
| /efi（sda1, 1G） | 121M（12%） | UKI+bootloader，正常 |  
| /var/log | 3.1G | journal 3.0G |  
| /var/cache | **18G** | distfiles 大头 |  
| sdb1 466G | 未挂载 | 数据盘闲置（扩容首选，→ 存储维护/） |  
  
## 已知优化点（按收益排序）  
  
1. journal 3.0G → `SystemMaxUse=500M`（journald.conf）  
2. /var/cache/distfiles → `eclean-dist`（操作 → pkg-软件信息/安装与变更/）  
3. 大件定位 → du + qfile 反查  
  
## 判定示例  
  
- "磁盘又满了" → 本节点分层法；"删了能释放多少" → du 预估 + 归属反查  
- "inode 使用率" → `df -i -h` 直读（IUse% 列；本机根分区约 10%，远低于空间使用率 73%——两者独立监测）  
