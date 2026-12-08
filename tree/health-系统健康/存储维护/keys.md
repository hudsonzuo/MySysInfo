intent: 方法, 状态  
alias: 扩容, 坏道, 磁盘维护, 磁盘快坏了, 文件系统检查, 加存储, swap, 交换分区, 交换空间, swap用了多少, swap大小  
keys: SMART, smartctl, fsck, e2fsck, resize2fs, mkswap, SwapTotal, /proc/meminfo, free -h, [SWAP]  
route: 空间水位与占用→health-系统健康/磁盘空间; 挂载配置→bootup-系统启动/05-init阶段/分区挂载; 硬盘硬件本体→floor-底层不变/硬件/存储; 内存机制本体→bootup-系统启动/03-内核阶段/内存管理  
scope: 本节点回答：存储设备日常维护（SMART 健康查证、fsck 时机、扩容路径与本机工具面实况）与 swap 现状三口径判读（free 交换行/lsblk [SWAP]/meminfo 键）  
not: 空间水位与占用（→ 同目录/磁盘空间）；挂载配置（→ bootup-系统启动/05-init阶段/分区挂载）；硬盘硬件本体（→ floor-底层不变/硬件/存储）；内存机制本体（→ bootup-系统启动/03-内核阶段/内存管理）  
