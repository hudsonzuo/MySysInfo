# 磁盘加密

路径：safe-安全/磁盘加密
定位：本机磁盘加密状态——有没有 LUKS 卷、crypttab 挂载声明、加密面覆盖情况
来源：实测 TOOL:cryptsetup, lsblk, ls；DIR:/dev/mapper
验证：2026-12-13

## 历史实测（快照，勿作现状）

快照日期：2026-12-13
再验证命令：lsblk -o NAME,FSTYPE,TYPE
再验证命令：cryptsetup isLuks /dev/sda3
再验证命令：ls /dev/mapper

- 快照当时：全盘无加密——lsblk 未见 crypto_LUKS（sda1 vfat / sda2 swap / sda3 ext4 / sdb1 ext4）；`cryptsetup isLuks /dev/sda3` 退出码 5（非 LUKS）；/etc/crypttab 不存在（无开机解密映射声明）
- swap 分区（sda2）亦未加密——休眠/交换数据落盘为明文

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| 磁盘加密了吗？ | `lsblk -o NAME,FSTYPE,TYPE` | FSTYPE 列出现 crypto_LUKS 即加密卷 |
| 某分区是 LUKS 吗？ | `cryptsetup isLuks /dev/sdXN` | 退出码 0=是、5=否（只读探测） |
| 开机怎么解密？ | `cat /etc/crypttab` | 无此文件=无开机解密映射 |
| 已解密的映射？ | `ls /dev/mapper` | dm 设备名即活跃映射 |

## 判定示例

- "硬盘加密了吗" → 本节点：lsblk 看全盘 + isLuks 复核
- "swap 加密了吗" → 本节点：lsblk 的 sda2 FSTYPE（非 crypt 类型即明文 swap）
- "怎么给磁盘加密" → 方法论问答（cryptsetup luksFormat 流程，本节点工具三角可支撑说明）

## 交叉

- 数据防泄的纵深（备份加密/文件级）→ safe-安全/数据备份；文件完整性 → safe-安全/防篡改
