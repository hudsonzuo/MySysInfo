intent: 型号, 状态  
alias: 通电时间, 磨损, 固件, 固态硬盘, 机械硬盘, 磁盘健康, 寿命, 磁盘, 通电时长  
keys: SMART, smartctl, sda, sdb, SSD, HDD, power on, power up, power-up  
route: 空间水位→health-系统健康/磁盘空间; 维护操作→health-系统健康/存储维护; 备份策略→safe-安全/数据备份  
scope: 本节点回答：硬盘本体（两盘型号/固件/序列号实测、SMART 快照与高龄盘结论、盘内固件与更新途径）  
not: 空间水位（→ health-系统健康/磁盘空间）；维护操作（→ health-系统健康/存储维护）；备份策略（→ safe-安全/数据备份）  
