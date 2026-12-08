# 加解密  
  
路径：OS基础信息/内核/安全/加解密  
来源：实测 /proc/config.gz  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- CONFIG_CRYPTO 计 **197** 项（全算法栈由 crypto API 统一供给）  
- 模块签名：SHA512 + RSA（密钥在构建时由 gentoo-kernel ebuild 生成于 portage temp，即一次性构建密钥）  
- 完整性子系统：INTEGRITY=y + IMA/EVM 在活动 LSM 栈（`ima,evm`；策略未配置 → 默认仅度量不强制）  
- device-mapper/dm-crypt：lsmod 未见 dm_* → **运行态未用**（无全盘加密；如需见 safe/数据备份与恢复策略）  
- zswap 压缩 lzo（见 内置功能）  
  
## 通用知识  
  
- IMA appraisal 开启后可文件级防篡改（配合 Secure Boot 才有意义）  
- 磁盘加密：dm-crypt(LUKS) 由 cryptsetup 管理（06 可装）  
