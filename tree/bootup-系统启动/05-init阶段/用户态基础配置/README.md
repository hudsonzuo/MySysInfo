# 用户态基础配置  
  
路径：bootup-系统启动/05-init阶段/用户态基础配置  
定位：init 期注入的系统级身份与环境四件套：主机名、locale、时区、RTC（用户级环境变量 → 07-用户会话阶段）  
来源：实测 FILE:/etc/hostname, /etc/locale.conf, /etc/localtime, /etc/adjtime；TOOL:timedatectl, hostnamectl, localectl  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
| 项 | 值 | 来源 |  
|---|---|---|  
| 主机名 | zhentu | /etc/hostname |  
| locale | LANG=zh_CN.UTF-8 | /etc/locale.conf（eselect 生成） |  
| 时区 | Asia/Shanghai（CST +0800，符号链接） | /etc/localtime → ../usr/share/zoneinfo/Asia/Shanghai |  
| RTC 基准 | **UTC**（adjtime 首行 0.000000） | /etc/adjtime |  
| 时钟同步 | ⚠ **未同步，NTP inactive** | timedatectl |  
  
## 通用知识  
  
- **三把ectl**：hostnamectl / localectl / timedatectl——同时写 /etc 配置并通知 systemd  
- **locale 链条**（Gentoo）：/etc/locale.gen 定义可用集 → `locale-gen` 生成 → `eselect locale set` 写 locale.conf；环境变量按 /etc/profile.d 顺序注入  
- **RTC=UTC vs LOCAL**：/etc/adjtime 首行（0=UTC，1=LOCAL）；双系统（Windows 默认 LOCAL）易互改时间；本机选 UTC  
- **adjtime 三行**：偏移秒 / 上次校准时间戳 / 是否 LOCAL  
  
## 调查方法  
  
- `timedatectl`（时区/RTC/NTP 一览）；`localectl status`；`hostnamectl`  
- 开 NTP：`timedatectl set-ntp true`（⚠ 本机待办：时钟当前未同步）  
  
## 子节点规划（待建）  
  
- 时区/ — zoneinfo 数据库、tzselect、夏令时（"时区怎么配置"判定于此，TOOL:timedatectl）  
  
## 交叉  
  
- locale 可用集生成（静态）→ OS-基础信息；NTP 网络侧 → net-网络  
