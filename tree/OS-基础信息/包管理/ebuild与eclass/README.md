# ebuild 与 eclass  
  
路径：OS基础信息/包管理/ebuild与eclass  
来源：实测 DIR:/var/db/repos/gentoo, DIR:/var/db/pkg；通用知识  
验证：2026-10-25  
  
## ebuild = 声明式构建配方  
  
- 文件名 = `分类/包名/包名-版本.ebuild`；核心变量：DESCRIPTION/HOMEPAGE/SRC_URI/SLOT/KEYWORDS/LICENSE/IUSE/RDEPEND/DEPEND/BDEPEND/IDEPEND  
- phase 函数：pkg_setup → src_unpack → src_prepare → src_configure → src_compile → src_test → src_install → pkg_preinst/pkg_postinst；各 phase 有 default_ 默认实现，ebuild 只写增量  
- EAPI（版本契约）决定默认行为与允许语法，现行 EAPI=8  
- Manifest：distfiles 哈希清单，sync 时逐项校验（本机 repos.conf 开 metamanifest 验证 + openpgp 仓库签名）  
  
## eclass = 可复用 phase 库  
  
- `inherit` 挂载；常用：cmake/meson（构建系统封装）、python-r1/python-single-r1（多目标）、git-r3（live 源码）、toolchain-funcs、flag-o-matic（过滤危险 CFLAGS）  
- eclass 提供默认 phase 与辅助函数（如 cmake_src_configure），与 ebuild 增量式协作  
  
## 仓库与安装数据库（本机布局）  
  
- 源码库：/var/db/repos/gentoo/——分类/包/ebuild + profiles/（profile 树，make.profile 符号链接入口）+ metadata/ + Manifest  
- **安装数据库**：/var/db/pkg/分类/包-版本/，每包一目录（CONTENTS 文件清单、USE、CFLAGS、环境快照）——本机 1577 目录 = 已装 1577 包；equery 的数据源即此（查询面 → pkg-软件信息）  
- 安装 = 按 ebuild 产出文件 + 记 CONTENTS → 卸载/替换按清单完整可逆  
