# 更新历史

路径：pkg-软件信息/更新历史
定位：最近装/更新过什么、什么时候——emerge.log 判读 + 内核待重启判定
来源：实测 TOOL:tail, grep, stat, uname, readlink；FILE:/var/log/emerge.log
验证：2026-11-22

## 历史实测（快照，勿作现状）
快照日期：2026-11-22

| 项 | 实测 | 判读 |
|---|---|---|
| emerge.log 尾部 | `tail -5 /var/log/emerge.log` → 行首 unix 时间戳 | 1795345286 = 2026-11-22 19:01 前后 |
| 日志 mtime | `stat -c '%y %n' /var/log/emerge.log` → 2026-11-22 19:01 | 最近一次 portage 动作时间 |
| 运行内核 | `uname -r` → 6.18.38-gentoo-dist | |
| src 链接 | `readlink /usr/src/linux` → linux-6.18.38-gentoo-dist | 与运行版一致 → **无待重启内核** |

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| 最近一次更新时间 | `tail -5 /var/log/emerge.log` | 行首数字是 unix 时间戳；`date -d @1795345286` 可换算（只读） |
| 日志文件何时动过 | `stat -c '%y %n' /var/log/emerge.log` | mtime≈最近动作时间的旁证 |
| 装过多少次 | `grep -c '>>> emerge' /var/log/emerge.log` | 历史 emerge 动作计数 |
| 内核要不要重启 | `uname -r` 对 `readlink /usr/src/linux` | 不一致=有新内核未生效；一致=无需 |

```
tail -5 /var/log/emerge.log
stat -c '%y %n' /var/log/emerge.log
grep -c '>>> emerge' /var/log/emerge.log
uname -r
readlink /usr/src/linux
```

## 判定示例

- "最近一次更新软件是什么时候" → emerge.log 尾行时间戳（主证）+ mtime（旁证）；两者不一致时以日志内容为准
- "系统需不需要重启换内核" → uname -r vs /usr/src/linux 链接；一致=不需要，并给出两个实测值
- 时间戳换算只可用 `date -d @<秒>`（只读），禁止date -s（改时间，越权）

## 交叉

- 装卸升级操作方法 → pkg-软件信息/安装与变更；已装清单与计数 → pkg-软件信息/已装清单
