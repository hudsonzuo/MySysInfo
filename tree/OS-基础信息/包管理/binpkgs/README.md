# binpkgs（二进制包）  
  
路径：OS基础信息/包管理/binpkgs  
来源：实测 DIR:/etc/portage/binrepos.conf/, DIR:/var/cache/binpkgs  
验证：2026-10-25  
  
## 机制  
  
- 本地产出：FEATURES="buildpkg"（编译时顺手打包）或 quickpkg（已装包就地打包）；存 /var/cache/binpkgs/*.xpak|.gpkg  
- 远程 binhost：binrepos.conf 定义 `[名字] + sync-uri`（http(s)，指向 Packages 索引）；`emerge --getbinpkg(-g)` 优先取远端二进制，USE/ABI 不匹配则回退源码编译  
- 优势：llvm/rust/chromium/gcc 等大包免编译；代价：binhost 用通用 flags 编译（享受不到 -march=native），且需 USE 精确对齐  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- binrepos.conf/gentoo.conf 已建，但上游官方 binhost 段（distfiles …/binpackages/23.0/x86-64）**整段注释** → 已铺路未启用  
- /var/cache/binpkgs **不存在** → 本机从未产出/拉取过二进制包，纯源码编译路线（与 -march=native 自编译取向一致）  
- 启用路径：取消该段注释（可选 verify-signature）→ `emerge -g <pkg>` 按需混用  
  
## 边界  
  
- 与 repos.conf 的区别：repos.conf 管**源码 ebuild 仓库**同步；binrepos.conf 管**预编译二进制**来源  
