# 包管理  
  
路径：OS基础信息/包管理  
定位：portage/ebuild 体系的**静态配置与机制**（软件查询/清单 → pkg-软件信息）  
来源：实测 FILE:/etc/portage/*, DIR:/var/db/pkg/, TOOL:emerge --info, TOOL:eselect  
验证：2026-10-24（2026-10-25 复核）  
  
## 历史实测（快照，勿作现状）
> 原分区：本机概要（实测）
快照日期：2026-10-24
  
- portage + ebuild；主仓库 gentoo @ /var/db/repos/gentoo，sync=**rsync.cn.gentoo.org**（官方 CN 镜像；Manifest 校验 + openpgp 签名全开），distfiles=**清华 TUNA**（GENTOO_MIRRORS）；无第三方 repo（eselect-repo.conf 空）  
- profile：`default/linux/amd64/23.0/desktop/plasma/systemd`——/etc/portage/make.profile 为**符号链接**直指仓库内 profiles/ 树  
- make.conf：`-march=native -O2 -pipe`（+RUSTFLAGS target-cpu=native）、ACCEPT_KEYWORDS=amd64、USE 增量仅 6 项（modules-sign secureboot dist-kernel markdown cuda torch，桌面全家由 profile 预置）、模块/SecureBoot 签名密钥同一对（/root/kernel_key.pem）——**逐变量全解 → [包管理配置/](包管理配置/)**  
- /etc/portage/ 子项（**均为目录**，多文件并存、按文件名排序叠加）：package.use（5 文件）、package.accept_keywords（apps/cuda/ollama）、package.license（5 文件）、package.mask（**空**）、savedconfig、repos.conf、binrepos.conf、postsync.d（50-eix-postsync）——分述见子节点  
- 已安装 **1577** 包（/var/db/pkg 实数，85 个分类）  
  
## 子节点  
  
| 节点 | 职责 |  
|---|---|  
| [包管理配置/](包管理配置/) | make.conf 逐变量全解（优化/mirror/签名密钥）、/etc/portage 配置面形态 |  
| [world与集合/](world与集合/) | world 文件（120 行）、@world/@system/@selected 语义、自定义 sets |  
| [USE系统/](USE系统/) | USE 展开链、CPU_FLAGS_X86/VIDEO_CARDS 等 USE_EXPAND |  
| [掩码与许可/](掩码与许可/) | KEYWORDS/~amd64 三道闸门；本机 nvidia/cuda/ML 全家放行清单 |  
| [ebuild与eclass/](ebuild与eclass/) | ebuild 语法/phase/eclass、仓库布局、/var/db/pkg 安装数据库 |  
| [binpkgs/](binpkgs/) | 二进制包机制；本机 binrepos.conf 已建但上游段注释态 |  
  
## 工具链  
  
| 动作 | 工具 |  
|---|---|  
| 安装/升级 | TOOL:emerge；TOOL:emerge --depclean |  
| profile | TOOL:eselect profile list/show |  
| 查询 | TOOL:equery、TOOL:eix（详见 pkg-软件信息） |  
  
## 边界规则  
  
- 软件是否安装/文件归属/大小/检索 → pkg-软件信息  
- 发行版↔包管理格式的锚定 → floor/底层不变/OS发行版  
- -march=native 的内核侧对照 → OS/内核/性能优化  
