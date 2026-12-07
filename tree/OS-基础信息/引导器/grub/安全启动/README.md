# grub × 安全启动  
  
路径：OS基础信息/引导器/grub/安全启动  
来源：通用知识（本机 grub 残留未用、SB disabled，无实测面；本机状态与开启路径 → [systemd-boot/安全启动/](../../../systemd-boot/安全启动/)）  
  
## 四密钥框架（总纲）  
  
- 链条完整性 = 公钥+签名逐级校验；四密钥：PK（平台钥，最高）→ KEK（密钥交换钥）→ db/dbx（允许/吊销签名库）  
- grub 在链条中的位置：固件 db 验 shim → shim 验 **grub** → grub 验内核（对比 systemd-boot：验完直接链 UKI）  
  
## shim → grub 经典链（预装 Windows 机器的主流方案）  
  
- 链条：固件 db 验 shim（微软签名）→ shim 用 db/**MOK** 验 grubx64.efi → grub 经 shim_lock 验内核  
- 自编译/自签 grub：需自建密钥签名 + MOK 注册（mokutil + MokManager enrollment 交互确认）  
- SB 开启时 grub 走 verified boot 路径：只加载已签名内核/initrd，未签名则拒绝（与 lockdown 联动）  
- grub.cfg 本身不在签名校验范围内 → 引出下条  
  
## sbat 与 BootHole  
  
- BootHole（CVE-2020-10713）：grub.cfg 解析缺陷，可绕链加载任意内核 → 行业以 **sbat**（SB Advanced Targeting）应对  
- sbat：shim/grub/内核 EFI stub 内嵌代际元数据；固件 dbx 撤销最低代际以下全部旧版  
- 教训：grub 方案的信任锚落在"grub 二进制签名"，配置文件不受保护 → UKI 方案（cmdline 一并打包签名）天生免疫此类问题  
  
## 历史实测（快照，勿作现状）
> 原分区：本机判定
  
- 本机 shim 服务对象是 systemd-boot（见 [systemd-boot/安全启动/](../../../systemd-boot/安全启动/)），与 grub 无关  
- 若未来切回 grub 并开 SB：grub-install 后对 grubx64.efi 自签 + MOK 注册；密钥注册/固件侧步骤同 sbctl 三步路径  
