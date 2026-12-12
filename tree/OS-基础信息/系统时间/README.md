# 系统时间

路径：OS-基础信息/系统时间
定位：本机时间三问——现在几点（本地/UTC/RTC 三钟）、时区是什么、有没有对时（NTP 状态）
来源：实测 TOOL:timedatectl, date；FILE:/etc/localtime
验证：2026-12-13

## 历史实测（快照，勿作现状）

快照日期：2026-12-13
再验证命令：timedatectl
再验证命令：readlink /etc/localtime
再验证命令：systemctl show -p ActiveState systemd-timesyncd

- 快照当时：时区 Asia/Shanghai (CST, +0800)；NTP service: inactive（systemd-timesyncd 未启用）；System clock synchronized: no；RTC 较 Universal 漂移约 10 秒（04:25:08 vs 04:25:18）
- /etc/localtime → ../usr/share/zoneinfo/Asia/Shanghai（软链指向时区数据库）
- chrony/chronyc 未安装；本机对时通道现状是"无活动 NTP 源"

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| 现在几点/时区？ | `timedatectl` | 三钟同览：Local/Universal/RTC + Time zone 行 |
| 时间准不准？ | `timedatectl` | 看 synchronized 与 NTP service 两行；RTC 漂移可对照 Universal 行 |
| 对时服务状态？ | `systemctl show -p ActiveState systemd-timesyncd` | 输出 ActiveState= 即状态；chrony 未装（求助项） |
| 时区怎么配的？ | `readlink /etc/localtime` | 软链指向 zoneinfo 即生效时区 |

## 判定示例

- "现在几点" → 本节点：timedatectl
- "时区是什么/怎么改时区" → 本节点（改法属方法论：重链 /etc/localtime 或 timedatectl set-timezone）
- "时间为什么不准" → 本节点：先查 synchronized/NTP 状态行
- "NTP 服务器是什么" → 域外倾向（本机无活动 NTP 源，如实陈述）

## 交叉

- 时区数据库内容 → floor-底层不变/OS发行版；启动期时钟读取（hwclock/RTC）→ bootup-系统启动
