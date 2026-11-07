# 大小与归属  
  
路径：pkg-软件信息/大小与归属  
定位：包↔文件↔磁盘三问——多大、含哪些文件、此文件属于谁  
来源：实测 TOOL:equery, qlist, qfile, qsize, du；DIR:/var/db/pkg/*/CONTENTS  
验证：2026-10-25  
  
## 命令对照（gentoolkit vs portage-utils）  
  
| 问题 | equery（gentoolkit） | portage-utils（更快） |  
|---|---|---|  
| 已装软件多大 | `equery size PKG` | `qsize PKG` |  
| 软件包含哪些文件 | `equery files PKG` | `qlist PKG` |  
| 此文件属于哪个包 | `equery belongs FILE` | `qfile FILE` |  
  
## 说明  
  
- 归属真身：/var/db/pkg/<cat>/<pkg>/CONTENTS（每包一份文件清单）——equery/qfile 都只是查它  
- **仅支持已安装**（源码编译，未装无文件记录）；未装时看 ebuild 的 src_install 或网上文件清单  
- `equery size` 只计 CONTENTS 内文件；构建缓存（distfiles、ccache、/var/tmp/portage）另算  
  
## 联动  
  
- 磁盘空间治理（du 大盘扫描 + equery size 定位大件）→ health-系统健康  
- 文件异常（归属缺失/被改）→ safe-安全 的完整性审计  
  
## 判定示例  
  
- "这 10G 哪来的" → du 定位目录后 `qfile` 反查归属 → 本节点 + health  
- "删了某文件怎么补救" → `qfile` 定位包 → 安装与变更/ 重装  
