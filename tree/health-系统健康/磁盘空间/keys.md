subject: 磁盘  
intent: 剩余, 占用, 水位  
alias: 占用定位, 分层定位, 磁盘满, 空间不足, 磁盘用量, 还剩多少, inode, inode使用率, 节点数, 文件节点  
keys: df, du, df -i, /var/cache, distfiles, journalctl --disk-usage  
route: 挂载与分区静态→bootup-系统启动/05-init阶段/分区挂载; 文件归属反查→pkg-软件信息/大小与归属; 磁盘健康→health-系统健康/存储维护  
scope: 本节点回答：分区水位监测与占用分层定位（df→du→journal 专项→qfile 反查的分层法、inode 使用率（df -i）、本机各位置用量实测、优化点排序）  
not: 挂载与分区静态（→ bootup-系统启动/05-init阶段/分区挂载）；文件归属反查（→ pkg-软件信息/大小与归属）；磁盘健康（→ 同目录/存储维护）  
