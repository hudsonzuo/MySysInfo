# 定时任务

路径：bootup-系统启动/05-init阶段/定时任务
定位：哪些任务会自动周期执行——cron 双层 + systemd timer 面
来源：实测 TOOL:crontab, ls, cat, systemctl, grep；FILE:/etc/crontab
验证：2026-11-22

## 历史实测（快照，勿作现状）
快照日期：2026-11-22

| 层 | 实测 | 说明 |
|---|---|---|
| /etc/crontab | 存在，全局变量段（SHELL/PATH/MAILTO） | 系统主调度表 |
| /etc/cron.d/ | `0hourly`、`dailyjobs` 两项 | cron.d 系统级任务目录 |
| 用户 crontab | `crontab -l` → 权限不够 | 本机 spool 目录限根——如实陈述 |
| systemd timer | `systemctl list-timers --all` | chkrootkit.timer、systemd-tmpfiles-clean.timer、eix-sync.timer 等 |

## 工具三角

| 问题 | 工具 | 要点 |
|---|---|---|
| 系统级 cron | `cat /etc/crontab` + `ls /etc/cron.d` | cron.d 下每文件一张表；cron.daily 等由 0hourly/dailyjobs 驱动 |
| 用户级 cron | `crontab -l` | 当前用户的表；权限受限时如实说明 |
| systemd 定时器 | `systemctl list-timers --all` | NEXT/LAST/UNIT 三列；`--all` 含未激活 |
| 某任务谁在跑 | `systemctl list-timers --all | grep <名>` | timer→service 对名 |

```
cat /etc/crontab
ls /etc/cron.d
crontab -l
systemctl list-timers --all
```

## 判定示例

- "有哪些定时任务会自动执行" → **三路并查**：`cat /etc/crontab` + `ls /etc/cron.d` + `systemctl list-timers --all`（缺一即注明该面未查）；**勿用 `--type=cron`（cron 非 systemd unit 类型必报错）**；crontab -l 权限受限时如实说明
- "cron 在跑吗" → `systemctl is-active cron` / `ps -eo comm | grep cron`（本机 cron 服务名以实测为准）

## 交叉

- timer 的 unit 编排机制 → OS-基础信息/init系统；登录会话自启动 → bootup-系统启动/07-用户会话阶段/XDG自启动
