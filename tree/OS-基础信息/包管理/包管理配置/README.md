# 包管理配置  
  
路径：OS基础信息/包管理/包管理配置  
来源：实测 FILE:/etc/portage/make.conf（1427B，2026-08-16 最后修改）  
验证：2026-10-25  
  
## make.conf 全解（本机）  
  
| 变量 | 值 | 说明 |  
|---|---|---|  
| COMMON_FLAGS → CFLAGS/CXXFLAGS/FCFLAGS/FFLAGS | `-march=native -O2 -pipe` | 全语言族统一本机优化（i5-14400F；注释行留档 resolve-march-native 的 alderlake 展开参数） |  
| RUSTFLAGS | 追加 `-C target-cpu=native` | rust 侧同等优化（rust 在 world） |  
| MAKEOPTS | `-j2 -l4` | 并发保守（10C16T 上明显偏低，可调空间） |  
| GENTOO_MIRRORS | `https://mirrors.tuna.tsinghua.edu.cn/gentoo` | **distfiles 源码包走 TUNA**；仓库 sync 走 rsync.cn.gentoo.org（两者分工，见 README） |  
| USE | `modules-sign secureboot dist-kernel markdown cuda torch` | **极简增量**——桌面全家（plasma/systemd/wayland/pipewire/nvidia…）由 profile 预置，非 make.conf 显式 |  
| MODULES_SIGN_KEY/CERT/HASH | /root/kernel_key.pem + /root/kernel_cert.pem + sha512 | 模块签名密钥（→ OS/内核/内核模块：树外 nvidia 重签即用此） |  
| SECUREBOOT_SIGN_KEY/CERT | **同一对密钥** | 引导链签名预留（→ OS/引导器/systemd-boot/安全启动：SB 未开、实际签名待核） |  
| L10N / LC_MESSAGES | zh-CN zh-TW en-GB / C.UTF-8 | 本地化与构建输出语言分离（报 bug 保持英文输出） |  
| TORCH_CUDA_ARCH_LIST | 8.6 | pytorch 只编 Ampere 代际（本机显卡） |  
  
## /etc/portage/ 配置面形态  
  
- **目录式配置**：package.use / package.accept_keywords / package.license / package.mask 均为目录，多文件按名排序叠加（00 前缀抢首位）  
- make.profile → 符号链接至仓库 profiles/ 树（profile 随仓库 sync 更新）  
- savedconfig/sys-kernel：内核 .config 落档（与 OS/内核/内核配置 呼应）  
- postsync.d/50-eix-postsync：sync 后自动 eix-update（eix 索引保鲜）  
- **未配置**：EMERGE_DEFAULT_OPTS、FEATURES（buildpkg 未开 → 无本机 binpkgs，见 binpkgs/）  
  
## 通用知识  
  
- make.conf 的 USE 等均为**增量**（profile 基础上 +/-）；某 flag 来源判定（profile vs make.conf vs package.use）→ USE系统/  
- stage3 出厂注释保留 catalyst 说明；完整示例 /usr/share/portage/config/make.conf.example  
