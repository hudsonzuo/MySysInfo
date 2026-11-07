# 安装与变更  
  
路径：pkg-软件信息/安装与变更  
定位：emerge 实务——装、卸、升级、清理四动作（USE/掩码等改变安装行为的机制 → OS-基础信息/包管理）  
来源：实测 TOOL:emerge, revdep-rebuild, eclean-dist；FILE:/var/lib/portage/world  
验证：2026-10-25  
  
## 装  
  
```  
emerge --ask --verbose PKG        # 装（-p/--pretend 只预览）  
emerge --search ...               # 简易检索（主力用 eix，→ 检索/）  
```  
  
- 先 `--pretend` 看 USE 展开与依赖树，再 `--ask` 落地  
- 本机源码编译为主（/var/cache/binpkgs 空）；编译耗时可 `--jobs`/make.conf MAKEOPTS 调（→ OS-基础信息/包管理/包管理配置）  
  
## 升级  
  
```  
emerge -avuDN @world    # 升级 world 及依赖（u=升级 D=完整依赖 N=新USE）  
```  
  
- @world = 122 行显式集；world_sets 空  
- abi 变更后孤儿库处理：portage 自动 preserved-libs 兜底，`emerge @preserved-rebuild` 收尾；老法 revdep-rebuild 仍可用  
  
## 卸  
  
```  
emerge --deselect PKG    # 从 world 摘除（先摘后清）  
emerge --ask --depclean  # 清无主依赖（危险：先 -p 预览）  
```  
  
## 清理  
  
- 源码包缓存：`eclean-dist`（distfiles）；二进制缓存：`eclean-pkg`（本机为空）  
- 磁盘占用定位联动 → health-系统健康/磁盘  
  
## 通用知识  
  
- 源码编译特性：装完才有文件记录（CONTENTS），故"未装先看文件清单"不可行  
- 任何卸/清动作先 `--pretend`；系统级变更后建议 `emerge --depclean -p` 复核  
- 配置文件更新：dispatch-conf/etc-update（etc 系，配置面 → OS-基础信息/包管理）  
  
## 判定示例  
  
- "装 X 的流程" → 本节点；"有什么可装" → 检索/  
