# 已装清单  
  
路径：pkg-软件信息/已装清单  
定位：本机装了什么——包级清单与图形程序入口两套视角  
来源：实测 TOOL:equery, eix；DIR:/var/db/pkg, /usr/share/applications  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）

快照日期：2026-10-25
再验证命令：equery list '*'
再验证命令：wc -l /var/lib/portage/world
再验证命令：ls /usr/share/applications

- 快照当时：包级全量 1587；world 显式安装 122 行；.desktop 214 个（含 firefox-esr、Edge、simplescreenrecorder、fcitx5 等）

## 包级清单

```
equery list '*'             # 全量
equery list '*XXX*'         # 模糊
equery l 'media-fonts/*tibetan*'   # 分类+通配
eix -I [-S 描述词]          # 只查已装
```

- 真身数据库：/var/db/pkg/<cat>/<pkg>/（每包一份元数据+CONTENTS）
- world 集（/var/lib/portage/world）只记**显式安装**——依赖装的不在其中；"用户主动装过什么"看 world，"机器上有什么"看全量

## 图形程序入口

- DIR:/usr/share/applications/（.desktop 清单，数量与内容以实测为准）
- 盘点法：`grep -l 'Categories=' *.desktop`；看命令 `grep -h '^Exec=' *.desktop | sort -u`
- KDE 全家桶随 plasma profile 进场，非用户手装
  
## 判定示例  
  
- "安装截图了吗" → 本节点：`eix -I -S 'screenshot'` + grep desktop 文件  
- "支持藏文显示吗" → 本节点：`equery l 'media-fonts/*tibetan*'`  
- "我的电脑安装了什么程序" → 本节点 + 分类法/（按分类组织答案）  
  
## 交叉  
  
- 想装未装的候选 → 检索/；装/卸动作 → 安装与变更/；某包文件明细 → 大小与归属/  
