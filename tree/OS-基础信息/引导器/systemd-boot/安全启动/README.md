# systemd-boot × 安全启动  
  
路径：OS基础信息/引导器/systemd-boot/安全启动  
来源：实测 TOOL:bootctl, efibootmgr, FILE:/sys/firmware/efi/efivars/, FILE:/etc/kernel/uki.conf, FILE:/etc/portage/make.conf  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
> 原分区：本机状态实测
快照日期：2026-10-24
  
| 项 | 状态 |  
|---|---|  
| Secure Boot | **disabled**（bootctl 与 efivars SecureBoot-* 一致） |  
| shim | **已在位**（Boot0004 链经 shimx64.efi）——开启 SB 的最大前置条件已具备 |  
| TPM2 | 无（无法做 measured boot） |  
| sbctl | 未安装（管理密钥/签名需要它） |  
| UKI 签名 | uki.conf 注释态；但 make.conf 已设 SECUREBOOT_SIGN_KEY/CERT=/root/kernel_key.pem（installkernel 另一配置路径，与 MODULES_SIGN 同一对密钥）→ **实际是否已签待核**（TOOL:sbverify） |  
| 模块签名 | 内核侧已强制（SIG_FORCE=y，见 OS/内核/内核模块）——**内核侧就绪，固件侧未开** |  
  
## 原理（四密钥逐级校验）  
  
- 链条完整性 = 公钥+签名逐级校验：固件用 db 验 shim → shim 用 db/MOK 验 systemd-boot → 验 UKI → UKI 内含 initramfs（**UKI 才能校验 initramfs**，普通 initramfs 做不到）  
- 四密钥：PK（平台钥，最高）→ KEK（密钥交换钥）→ db/dbx（允许/吊销签名库）  
- 出厂预装 Windows 场景：shim 负责验 grub；自装 Linux 用 shim 接入最方便  
- 管理员可重设四密钥（setup mode 下）；lockdown LSM 在 SB 开启后自动激活（联动 OS/内核/安全/攻击面削减）  
- grub 侧机制（shim→grub 链、MOK/sbat）另见 [grub/安全启动/](../../grub/安全启动/)  
  
## 两条接入路线  
  
| 路线 | 链条 | 要点 |  
|---|---|---|  
| **shim 转发（本机 Boot0004）** | shimx64.efi → systemd-bootx64.efi | shim（MS 签名）用 db/MOK 验 systemd-boot；systemd-boot 遵循 shim 协议（bootctl 功能面实测含 SHIM 锁定） |  
| 原生 | 固件 db 直验 systemd-bootx64.efi | 需自有密钥入 db（sbctl enroll），不依赖微软信任链 |  
  
- systemd-boot 自身**无 MOK 管理界面**；MOK 注册靠 shim 附带的 MokManager，或直接 sbctl 把自签密钥写入 db（后者免去 MOK 交互）  
- 条目级：systemd-boot 只执行 EFI 映像，签名校验交回固件 → UKI 被完整验签（cmdline/initramfs 一体，见 ../README 的 UKI 组装链）  
  
## 签名对象清单（开启 SB 时，sbctl 视角）  
  
| 对象 | 路径 | 机制 |  
|---|---|---|  
| systemd-boot 本体 | /efi/EFI/systemd/systemd-bootx64.efi（+默认回退路径副本） | sbctl sign 或 bootctl 更新后重签 |  
| UKI | /efi/EFI/Linux/*.efi | /etc/kernel/uki.conf 或 make.conf SECUREBOOT_SIGN_* 指定密钥 → ukify 打包时自动签 |  
| 内核模块 | /lib/modules/* | 内核侧 SIG_FORCE 已强制（与固件无关，见 OS/内核/内核模块） |  
  
## 开启路径（待办，三步）  
  
1. `emerge sbctl` → `sbctl create-keys && sbctl enroll-keys -m`（-m=计入微软密钥，兼容 Boot0000 Windows）  
2. 落实 UKI 签名密钥（uki.conf 解注释或确认 make.conf 路径生效）→ 重装内核触发重签  
3. 固件开 SB；验证 `bootctl status | grep -i secure`  
