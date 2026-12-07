# 软件信息  
  
路径：pkg-软件信息  
定位：ebuild 体系下的软件四职——**查（检索/清单）、装（安装与变更）、归属（大小与文件）、分类**  
来源：实测 TOOL:equery, eix, qlist, qfile；FILE:/var/lib/portage/world；DIR:/var/db/pkg, /var/db/repos/gentoo  
验证：2026-10-25  
  
## 子节点  
  
- [检索/](检索/) — 三向查找：描述→名称、片段→名称、文件→软件  
- [已装清单/](已装清单/) — 本机装了什么：equery/eix 已装查询、图形入口盘点  
- [安装与变更/](安装与变更/) — emerge 装/卸/升级/清理实务  
- [大小与归属/](大小与归属/) — size / files / belongs 三问  
- [分类法/](分类法/) — 用户价值分类（本树标准）与另两体系对照  
  
## 历史实测（快照，勿作现状）
> 原分区：实测概要（2026-10-25）
快照日期：2026-10-25
  
| 项 | 值 |  
|---|---|  
| 已装包 | **1587**（`equery list '*' | wc -l`） |  
| world 显式集 | 122 行（依赖不入 world） |  
| 图形入口 | /usr/share/applications/ 214 个 .desktop |  
| 仓库 | 仅 gentoo（/var/db/repos/） |  
| binpkgs 缓存 | 空（源码编译为主） |  
| 工具面 | gentoolkit（equery、revdep-rebuild、eclean-dist）+ portage-utils（qlist、qfile）+ eix 均可用 |  
  
## 边界  
  
- USE/掩码/ebuild 机制与**格式配置** → OS-基础信息/包管理  
- 软件安装后的**服务运行态** → bootup-系统启动；磁盘占用治理 → health-系统健康  
- 检查文件是否存在  → 使用ls、find等命令即可
