# 内核配置  
  
路径：OS基础信息/内核/内核配置  
来源：实测 FILE:/proc/config.gz（CONFIG_IKCONFIG=y）  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- 配置内嵌内核：`zcat /proc/config.gz`（亦有 /usr/lib/modules/6.18.38-gentoo-dist/config）  
- 头部：`Linux/x86_64 6.18.38 Kernel Configuration`（Automatically generated）  
- 由 gentoo-kernel-6.18.38 ebuild 生成（模块签名密钥路径暴露构建现场：/var/tmp/portage/sys-kernel/gentoo-kernel-6.18.38/temp/kernel_key.pem）  
- 关键基线：PREEMPT_DYNAMIC=y、MODULES=y、EFI_STUB=y、HZ_300=y、IKCONFIG=y  
  
## 通用知识  
  
- 查单项：`zcat /proc/config.gz | grep CONFIG_XXX`（=y 内置 / =m 模块 / 未编译）  
- **问"内核版本"→ `uname -r` / `cat /proc/version`**（直接来源，勿在配置文件里 grep 版本，CONFIG_VERSION 等字段并不存在）  
- gentoo 定制路径：/etc/portage/package.use 改 sys-kernel/gentoo-kernel USE；savedconfig 可固化自定义  
- dist-kernel vs 自编译：dist-kernel 跟随 @world 升级，配置由 gentoo 维护  
