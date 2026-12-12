# 检索  
  
路径：pkg-软件信息/检索  
定位：仓库里"有什么可装"——从任何线索到包名的三向查找  
来源：实测 TOOL:eix, equery, qfile, qsearch；DIR:/var/db/repos/gentoo  
验证：2026-10-25  
  
## 三向查找  
  
| 方向 | 主力命令 | 轻量替代 |  
|---|---|---|  
| 描述→名称 | `EIX_LIMIT=0 eix -S 'DESC' --format '<name>\n'` | `qsearch <词>` |  
| 名字片段→名称 | `EIX_LIMIT=0 eix -s XXX` | `qsearch XXX` |  
| 文件→软件 | `equery b FILE` | `qfile FILE`（更快） |  
| 分类浏览 | `eix --catalog 'media-video/*'` | 遍历 /var/db/repos/gentoo/<cat>/ |  
  
## 历史实测（快照，勿作现状）
> 原分区：当前环境实测示例
快照日期：2026-10-25
  
- `eix -S 'screenshot'` 找截图工具；`grep -i "截图\|screen" /usr/share/applications/*` 找已装图形入口  
- 播放器类：`EIX_LIMIT=0 eix -S "player" 'media-video/*'`（media-video 已装 ffmpeg、mplayer 等）  
- 线索翻译（用户口语→检索词）：浏览器→browser、平板→pda、维语→Uyghur（联动 locale/字体/输入法，m17n 原生支持维藏文）  
  
## 通用知识  
  
- eix 依赖索引缓存：`eix-update`（或 emerge 后自动同步）——查不到新包先怀疑索引旧  
- 文件→包仅对**已装**有效（源码编译，未装无文件记录 → 大小与归属/）  
- 仓库仅 gentoo 一棵树；加 overlay 后检索面随之扩大（本机无 overlay）  
  
## 判定示例  
  
- "有没有能做 X 的软件" → 本节点（描述→名称）  
- "这个命令是哪个包装的" → 本节点（文件→软件）  
  
## 交叉  
  
- 查到之后的安装 → 安装与变更/；只看已装的 → 已装清单/  
