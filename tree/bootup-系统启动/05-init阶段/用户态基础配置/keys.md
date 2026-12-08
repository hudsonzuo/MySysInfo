intent: 状态
alias: 时区, 主机名, 查看主机名, 机器名, 语言环境, 时间配置, 时钟, 对时, 时间同步, 时间准不准, 网络对时, NTP同步, 和网络对时了吗
keys: hostname, locale, RTC, timedatectl, hostnamectl, localectl, adjtime, NTP, Asia/Shanghai, synchronized
route: locale 可用集生成→OS-基础信息; NTP 网络侧→net-网络
scope: 本节点回答：系统级身份与环境四件套实测（主机名、locale、时区、RTC 基准与 NTP 同步状态；三把ectl 的用法）
not: locale 可用集生成（→ OS-基础信息）；NTP 网络侧（→ net-网络）
