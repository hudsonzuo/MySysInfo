subject: 定时任务
intent: 状态
alias: cron, crontab, 定时执行, 自动执行, 周期任务, systemd timer, 定时器, 计划任务
keys: crontab -l, /etc/crontab, cron.d, list-timers, 0hourly, dailyjobs
route: timer 的 unit 机制→OS-基础信息/init系统; 用户级自动启动→bootup-系统启动/07-用户会话阶段/XDG自启动
scope: 本节点回答：系统级与用户级定时任务清单实测（/etc/crontab 与 cron.d 系统路径、crontab -l 用户面、systemctl list-timers 的 timer 面、两级对账）
not: timer 的 unit 机制（→ OS-基础信息/init系统）；用户会话自启动（→ bootup-系统启动/07-用户会话阶段/XDG自启动）
