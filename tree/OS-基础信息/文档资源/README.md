# 文档资源

路径：OS-基础信息/文档资源
定位：本机手册与文档资源在哪——man 页体系（路径/节/条目数）、whatis 索引可用性、/usr/share/doc 包文档
来源：实测 TOOL:man, ls；DIR:/usr/share/man, /usr/share/doc
验证：2026-12-13

## 历史实测（快照，勿作现状）

快照日期：2026-12-13
再验证命令：man -w ls
再验证命令：ls /usr/share/man
再验证命令：ls /usr/share/doc

- 快照当时：`man -w ls` → /usr/share/man/man1/ls.1.bz2；/usr/share/man 下含各语言区（ar/ca/cs/…）与 man1~man8 各节；/usr/share/doc 共 1277 个包文档目录
- **whatis 索引库为空**（`man -k` 无结果）——apropos 不可用；如需关键词检索须管理员运行 mandb/makewhatis 重建（求助项，非 agent 可自愈）

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| 某命令的手册在哪？ | `man -w <cmd>` | 直达该页文件路径（含压缩格式） |
| man 手册装在哪？ | `ls /usr/share/man` | 顶层为节目录（man1~man8）+ 语言区 |
| 有多少包文档？ | `ls /usr/share/doc` | 一包一目录 |
| 关键词搜手册？ | `man -k <词>` | 本机 whatis 库空——如实陈述并求助 |

## 判定示例

- "man 手册在哪个目录" → 本节点：ls /usr/share/man
- "怎么查 xx 命令的手册" → 本节点：man -w 定位 + man 阅读（方法论）
- "apropos 怎么用不了" → 本节点：whatis 库空是本机实测事实

## 交叉

- 工具参数的适配材料链（man→S2）→ 详设 §5.4（机制层非本树）；系统组件安装面 → pkg-软件信息/已装清单
