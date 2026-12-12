intent: 加密, 状态
alias: 磁盘加密了吗, 有没有加密, LUKS 状态, swap 加密
keys: cryptsetup, LUKS, luks, crypttab, crypto_LUKS, isLuks, mapper, dm
route: 备份加密策略→safe-安全/数据备份; 文件完整性→safe-安全/防篡改
scope: 本节点回答：全盘/分区 LUKS 加密状态、crypttab 声明、解密映射（lsblk + cryptsetup 只读探测）
not: 备份介质加密策略（→ 数据备份）；文件级校验（→ 防篡改）
