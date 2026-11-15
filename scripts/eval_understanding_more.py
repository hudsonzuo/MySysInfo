#!/usr/bin/env python3
"""understanding 路由评测·扩充题库（more1）。

题目来源：../MySysInfo.agent_00/tests/question_bank.py（8 知识包 ≈244 问），
按本项目知识树重锚期望路径：有把握处挂深路径，不确定处锚一级节点。
评测口径与 eval_understanding.py 一致（路由命中为主，leaf 不断言）；
kind 位携带原知识包标签（ki1..ki8）用于分包统计。
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from eval_understanding import score_one
from mysysinfo.treeindex import TreeIndex
from mysysinfo.understanding import understand

FLOOR = "floor-底层不变"
OS = "OS-基础信息"
BOOT = "bootup-系统启动"
HEALTH = "health-系统健康"
PAM = "pam-授权管理"
PKG = "pkg-软件信息"
NET = "net-网络"
SAFE = "safe-安全"

CASES = [
    ("ki1", "这台电脑的CPU是什么型号", [FLOOR + "/硬件/cpu"], "in", None),
    ("ki1", "CPU有几个核心几个线程", [FLOOR + "/硬件/cpu"], "in", None),
    ("ki1", "CPU是什么架构的，x86还是arm", [FLOOR + "/硬件/cpu"], "in", None),
    ("ki1", "内存容量多大", [FLOOR + "/硬件/存储/内存"], "in", None),
    ("ki1", "内存条是什么型号", [FLOOR + "/硬件/存储/内存"], "in", None),
    ("ki1", "硬盘容量一共多大", [FLOOR + "/硬件/存储/硬盘"], "in", None),
    ("ki1", "两块硬盘分别是什么型号", [FLOOR + "/硬件/存储/硬盘"], "in", None),
    ("ki1", "机器上有nvme硬盘吗", [FLOOR + "/硬件/存储"], "in", None),
    ("ki1", "内存条插了几个槽位", [FLOOR + "/硬件/存储/内存"], "in", None),
    ("ki1", "主板是什么厂商什么型号", [FLOOR + "/硬件/主板"], "in", None),
    ("ki1", "固件版本是多少", [FLOOR + "/硬件/主板/固件"], "in", None),
    ("ki1", "BIOS发布日期是哪天", [FLOOR + "/硬件/主板/固件"], "in", None),
    ("ki1", "显卡是什么型号", [FLOOR + "/硬件/显示/显卡"], "in", None),
    ("ki1", "显卡在用哪个驱动", [FLOOR + "/硬件/显示/显卡"], "in", None),
    ("ki1", "显存有多大", [FLOOR + "/硬件/显示/显卡"], "in", None),
    ("ki1", "支持蓝牙吗", [FLOOR + "/硬件/网络/蓝牙"], "in", None),
    ("ki1", "蓝牙适配器在位吗，有没有被禁用", [FLOOR + "/硬件/网络/蓝牙"], "in", None),
    ("ki1", "网口是什么速率的", [FLOOR + "/硬件/网络/有线网卡"], "in", None),
    ("ki1", "有无线网卡吗", [FLOOR + "/硬件/网络/无线网卡"], "in", None),
    ("ki1", "支持打印机吗", [FLOOR + "/硬件"], "in", None),
    ("ki1", "打印机的配置查一下", [FLOOR + "/硬件"], "in", None),
    ("ki1", "有扫描仪吗", [FLOOR + "/硬件"], "in", None),
    ("ki1", "摄像头能识别出来吗", [FLOOR + "/硬件"], "in", None),
    ("ki1", "声卡是什么芯片", [FLOOR + "/硬件"], "in", None),
    ("ki1", "键盘鼠标是什么设备", [FLOOR + "/硬件/输入"], "in", None),
    ("ki1", "U盘插上能认出来吗", [FLOOR + "/硬件"], "in", None),
    ("ki1", "这台机器硬件配置整体看一下", [FLOOR + "/硬件"], "in", None),
    ("ki1", "安装的是什么系统", [FLOOR], "in", None),
    ("ki1", "什么发行版，版本号多少", [FLOOR], "in", None),
    ("ki1", "os版本是多少", [FLOOR], "in", None),

    ("ki2", "系统启动安全吗，安全启动开了没有", [OS + "/引导器"], "in", None),
    ("ki2", "安全启动的密钥PK/KEK/db配置情况如何", [OS + "/引导器"], "in", None),
    ("ki2", "引导器是grub还是systemd-boot", [OS + "/引导器"], "in", None),
    ("ki2", "efibootmgr能查到什么引导信息", [OS + "/引导器"], "in", None),
    ("ki2", "secure boot现在是什么状态", [OS + "/引导器"], "in", None),
    ("ki2", "用UKI方式引导吗", [OS + "/引导器"], "in", None),
    ("ki2", "内核版本是多少", [OS + "/内核"], "in", None),
    ("ki2", "内核源码用的是哪个包", [OS + "/内核"], "in", None),
    ("ki2", "内核build配置支持NTFS吗", [OS + "/内核/内置功能"], "in", None),
    ("ki2", "支持btrfs文件系统吗", [OS + "/内核/内置功能"], "in", None),
    ("ki2", "exfat内核支持吗", [OS + "/内核/内置功能"], "in", None),
    ("ki2", "swappiness参数现在是多少", [OS + "/内核/配置变量"], "in", None),
    ("ki2", "内核参数持久化在哪里配置", [OS + "/内核/配置变量"], "in", None),
    ("ki2", "sysctl里vm域参数有哪些", [OS + "/内核/配置变量"], "in", None),
    ("ki2", "主板上的RTC时钟现在几点", [OS], "in", None),
    ("ki2", "硬件时钟按UTC还是本地时间走", [OS], "in", None),
    ("ki2", "/etc/adjtime有时钟漂移纠正吗", [OS], "in", None),
    ("ki2", "电源管理情况说明一下", [OS], "in", None),
    ("ki2", "电池的电量和充电状态怎么看", [OS], "in", None),
    ("ki2", "CPU温度高不高", [OS], "in", None),
    ("ki2", "风扇转速和传感器读数看一下", [OS], "in", None),
    ("ki2", "屏幕背光亮度调节范围是多少", [OS], "in", None),
    ("ki2", "acpi能查到什么供电信息", [OS], "in", None),
    ("ki2", "initramfs镜像里有哪些文件", [OS], "in", None),
    ("ki2", "initramfs是独立的还是合在UKI里", [OS], "in", None),
    ("ki2", "init system是systemd吗", [OS + "/init系统"], "in", None),
    ("ki2", "系统怎么安装软件", [OS + "/包管理"], "in", None),
    ("ki2", "emerge怎么按描述搜索可装的包", [OS + "/包管理"], "in", None),
    ("ki2", "现在用的什么profile", [OS + "/包管理"], "in", None),
    ("ki2", "/etc/portage目录下有哪些配置文件", [OS + "/包管理"], "in", None),

    ("ki3", "我的电脑是怎么启动起来的", [BOOT], "in", None),
    ("ki3", "开机耗时多长", [BOOT], "in", None),
    ("ki3", "哪个服务拖慢了开机速度", [BOOT], "in", None),
    ("ki3", "开机后所有分区都自动挂载了吗", [BOOT + "/05-init阶段/分区挂载"], "in", None),
    ("ki3", "swap是开机自动启用的吗", [BOOT + "/05-init阶段/分区挂载"], "in", None),
    ("ki3", "fstab的mount选项都是什么意思", [BOOT + "/05-init阶段/分区挂载"], "in", None),
    ("ki3", "时区怎么配置的", [BOOT + "/05-init阶段/用户态基础配置"], "in", None),
    ("ki3", "主机名是什么，在哪配置", [BOOT + "/05-init阶段/用户态基础配置"], "in", None),
    ("ki3", "locale设置了什么", [BOOT + "/05-init阶段/用户态基础配置"], "in", None),
    ("ki3", "默认启动到哪个target", [BOOT + "/05-init阶段/用户态基础配置"], "in", None),
    ("ki3", "调查一下开机启动项", [BOOT + "/02-bootloader阶段"], "in", None),
    ("ki3", "grub的启动项配置在哪个文件", [BOOT + "/02-bootloader阶段"], "in", None),
    ("ki3", "哪些内核模块开机自动加载", [BOOT + "/05-init阶段/内核模块加载"], "in", None),
    ("ki3", "modules-load.d里配了哪些模块", [BOOT + "/05-init阶段/内核模块加载"], "in", None),
    ("ki3", "modprobe.d里有没有模块黑名单", [BOOT + "/05-init阶段/内核模块加载"], "in", None),
    ("ki3", "usbhid模块的参数是什么", [BOOT + "/05-init阶段/内核模块加载"], "in", None),
    ("ki3", "内核模块加载失败过吗", [BOOT + "/05-init阶段/内核模块加载"], "in", None),
    ("ki3", "异常的内核模块加载查一下", [BOOT + "/05-init阶段/内核模块加载"], "in", None),
    ("ki3", "哪些服务是开机自启的", [OS + "/init系统/基础服务"], "in", None),
    ("ki3", "sshd服务在跑吗", [OS + "/init系统/基础服务"], "in", None),
    ("ki3", "auditd状态查一下", [OS + "/init系统/基础服务"], "in", None),
    ("ki3", "cronie定时任务服务正常吗", [OS + "/init系统/基础服务"], "in", None),
    ("ki3", "ollama服务怎么查看状态", [OS + "/init系统/基础服务"], "in", None),
    ("ki3", "systemd的unit有哪些类型", [OS + "/init系统/服务接口/服务单元"], "in", None),
    ("ki3", "bluetooth这个unit的配置内容是什么", [OS + "/init系统/服务接口/服务单元"], "in", None),
    ("ki3", "本次启动有没有失败的服务", [HEALTH], "in", None),
    ("ki3", "登录阶段logind做了什么", [BOOT + "/06-login阶段"], "in", None),
    ("ki3", "现在有哪些登录会话", [BOOT + "/06-login阶段/会话管理"], "in", None),
    ("ki3", "桌面环境自启动了哪些程序", [BOOT + "/07-用户会话阶段/XDG自启动"], "in", None),
    ("ki3", "/etc/xdg/autostart里有什么", [BOOT + "/07-用户会话阶段/XDG自启动"], "in", None),

    ("ki4", "系统最近有什么报错", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "错误日志汇总一下", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "跨启动的报错日志有什么异常", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "系统里有没有coredump记录", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "gwenview崩溃了，错误日志里有什么", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "服务反复重启的报错记录有吗", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "OOM有没有杀过进程", [HEALTH + "/日志与报错"], "in", None),
    ("ki4", "系统整体运行状态健康吗", [HEALTH], "in", None),
    ("ki4", "系统资源总体使用情况", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "CPU占用率现在高吗", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "内存占用多少，够用吗", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "available内存还剩多少", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "哪些进程最耗CPU", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "哪个进程吃内存最多", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "磁盘IO压力大不大", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "系统负载均值是多少", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "swap换页压力大不大", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "上下文切换频率正常吗", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "有没有僵尸进程", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "进程74351在做什么", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "磁盘空间还剩多少", [HEALTH + "/磁盘空间"], "in", None),
    ("ki4", "根分区快满了吗", [HEALTH + "/磁盘空间"], "in", None),
    ("ki4", "/var/log占了多大空间", [HEALTH + "/磁盘空间"], "in", None),
    ("ki4", "journal日志占用了多少空间", [HEALTH + "/磁盘空间"], "in", None),
    ("ki4", "inode会不会耗尽", [HEALTH + "/磁盘空间"], "in", None),
    ("ki4", "磁盘哪个目录最占空间", [HEALTH + "/磁盘空间"], "in", None),
    ("ki4", "电脑最近怎么老卡", [HEALTH], "in", None),
    ("ki4", "机器反应慢，帮我排查一下", [HEALTH], "in", None),
    ("ki4", "资源占用情况汇总一下", [HEALTH + "/资源占用"], "in", None),
    ("ki4", "lynis体检结果怎么样", [SAFE], "in", None),

    ("ki5", "我的密码过期了吗", [PAM + "/账户/密码"], "in", None),
    ("ki5", "账号什么时候到期", [PAM + "/账户/密码"], "in", None),
    ("ki5", "密码策略是什么要求", [PAM + "/账户/密码"], "in", None),
    ("ki5", "密码多久必须换一次", [PAM + "/账户/密码"], "in", None),
    ("ki5", "我的密码上次什么时候改的", [PAM + "/账户/密码"], "in", None),
    ("ki5", "我的账户被锁定了吗", [PAM + "/账户/锁定"], "in", None),
    ("ki5", "root账户是锁定状态吗", [PAM + "/账户/锁定"], "in", None),
    ("ki5", "系统里有哪些用户账户", [PAM + "/账户"], "in", None),
    ("ki5", "aing这个账户的详细信息", [PAM + "/账户"], "in", None),
    ("ki5", "我在哪些用户组里", [PAM + "/账户/组"], "in", None),
    ("ki5", "wheel组里都有谁", [PAM + "/账户/组"], "in", None),
    ("ki5", "passwd文件每栏是什么意思", [PAM + "/账户"], "in", None),
    ("ki5", "shadow里存了什么", [PAM + "/账户"], "in", None),
    ("ki5", "useradd新建用户的默认配置是什么", [PAM + "/账户"], "in", None),
    ("ki5", "useradd默认的shell是什么", [PAM + "/账户"], "in", None),
    ("ki5", "密码哈希用的什么算法", [PAM + "/账户"], "in", None),
    ("ki5", "root能从tty12登录吗", [PAM], "in", None),
    ("ki5", "哪些人什么时间允许登录", [PAM], "in", None),
    ("ki5", "time.conf配置了什么限制", [PAM], "in", None),
    ("ki5", "登录失败几次会锁账户", [PAM], "in", None),
    ("ki5", "nologin文件存在吗，还能登录吗", [PAM], "in", None),
    ("ki5", "tty是怎么激活的，agetty读什么配置", [PAM + "/登录触发/字符环境"], "in", None),
    ("ki5", "su的时候PAM怎么校验", [PAM + "/PAM"], "in", None),
    ("ki5", "/etc/pam.d/su的配置规则是什么", [PAM + "/PAM"], "in", None),
    ("ki5", "sudo和su的PAM配置有何不同", [PAM + "/PAM"], "in", None),
    ("ki5", "pam_unix支持哪些功能类型", [PAM + "/PAM/模块"], "in", None),
    ("ki5", "pam_limits限制了什么", [PAM + "/PAM/模块"], "in", None),
    ("ki5", "limits.conf的内容是什么", [PAM + "/PAM/模块"], "in", None),
    ("ki5", "登录会话的环境变量怎么注入", [PAM + "/PAM"], "in", None),
    ("ki5", "PAM的四大管理组是什么", [PAM + "/PAM/四类阶段"], "in", None),

    ("ki6", "安装截图工具了吗", [PKG + "/已装清单"], "in", None),
    ("ki6", "有播放器吗，装的什么", [PKG + "/已装清单"], "in", None),
    ("ki6", "虚拟机软件装了吗", [PKG + "/已装清单"], "in", None),
    ("ki6", "有词典软件吗", [PKG + "/已装清单"], "in", None),
    ("ki6", "聊天工具装了吗", [PKG + "/已装清单"], "in", None),
    ("ki6", "装了什么游戏", [PKG + "/已装清单"], "in", None),
    ("ki6", "办公软件装了哪些", [PKG + "/已装清单"], "in", None),
    ("ki6", "图像处理软件装了什么", [PKG + "/已装清单"], "in", None),
    ("ki6", "系统装了什么软件", [PKG + "/已装清单"], "in", None),
    ("ki6", "系统装了什么浏览器", [PKG + "/已装清单"], "in", None),
    ("ki6", "装了什么输入法", [PKG + "/已装清单"], "in", None),
    ("ki6", "播放器推荐装什么", [PKG + "/检索"], "in", None),
    ("ki6", "帮我找一个浏览器的程序", [PKG + "/检索"], "in", None),
    ("ki6", "想装个录屏软件有什么可选", [PKG + "/检索"], "in", None),
    ("ki6", "有没有下载工具可装", [PKG + "/检索"], "in", None),
    ("ki6", "邮件客户端有什么可选的", [PKG + "/检索"], "in", None),
    ("ki6", "这个软件还有别的版本可装吗", [PKG + "/检索"], "in", None),
    ("ki6", "描述里带screenshot的软件有哪些", [PKG + "/检索"], "in", None),
    ("ki6", "名字里有fcitx的包都有哪些", [PKG + "/检索"], "in", None),
    ("ki6", "firefox这个软件包大小是多少", [PKG + "/大小与归属"], "in", None),
    ("ki6", "mpv这个软件包多大", [PKG + "/大小与归属"], "in", None),
    ("ki6", "firefox开了哪些USE标志", [PKG + "/大小与归属"], "in", None),
    ("ki6", "全局USE在哪里配置", [PKG + "/大小与归属"], "in", None),
    ("ki6", "/usr/bin/xargs属于哪个包", [PKG + "/大小与归属"], "in", None),
    ("ki6", "/usr/bin/htop是哪个软件装的", [PKG + "/大小与归属"], "in", None),
    ("ki6", "firefox这个包装了哪些文件", [PKG + "/大小与归属"], "in", None),
    ("ki6", "支持藏文显示吗", [PKG], "in", None),
    ("ki6", "维语支持吗", [PKG], "in", None),
    ("ki6", "日文显示支持吗", [PKG], "in", None),
    ("ki6", "都装了哪些字库", [PKG], "in", None),

    ("ki7", "本机IP地址是多少", [NET + "/基础配置"], "in", None),
    ("ki7", "网络接口列表和链路状态看一下", [NET + "/基础配置"], "in", None),
    ("ki7", "网络是DHCP还是静态配置", [NET + "/基础配置"], "in", None),
    ("ki7", "网络的DHCP租约信息看一下", [NET + "/基础配置"], "in", None),
    ("ki7", "网络接口的协商速率是多少", [NET + "/基础配置"], "in", None),
    ("ki7", "本机MAC地址是什么", [NET + "/基础配置"], "in", None),
    ("ki7", "有IPv6地址吗", [NET + "/基础配置"], "in", None),
    ("ki7", "有没有桥接或虚拟网络接口", [NET + "/基础配置"], "in", None),
    ("ki7", "接口MTU是多少", [NET + "/基础配置"], "in", None),
    ("ki7", "都有哪些端口在监听", [NET + "/端口与负载"], "in", None),
    ("ki7", "80端口有没有服务监听", [NET + "/端口与负载"], "in", None),
    ("ki7", "22端口通不通，nc测一下", [NET + "/端口与负载"], "in", None),
    ("ki7", "本机开放端口扫描一下", [NET + "/端口与负载"], "in", None),
    ("ki7", "当前的TCP连接有哪些", [NET + "/端口与负载"], "in", None),
    ("ki7", "DNS服务器配置的是什么", [NET + "/基础配置"], "in", None),
    ("ki7", "baidu.com能解析吗", [NET + "/通达检查"], "in", None),
    ("ki7", "域名解析耗时正常吗", [NET + "/通达检查"], "in", None),
    ("ki7", "外网通不通，ping测试一下", [NET + "/通达检查"], "in", None),
    ("ki7", "到8.8.8.8延迟多少", [NET + "/通达检查"], "in", None),
    ("ki7", "到github.com的路径经过哪些节点", [NET + "/通达检查"], "in", None),
    ("ki7", "外面能连进我的机器吗", [NET + "/通达检查"], "in", None),
    ("ki7", "网络有没有丢包", [NET + "/通达检查"], "in", None),
    ("ki7", "网络连接统计信息看一下", [NET + "/端口与负载"], "in", None),
    ("ki7", "无线网络信号质量怎么样", [NET + "/基础配置/无线"], "in", None),
    ("ki7", "网络接口的收发包统计", [NET + "/端口与负载"], "in", None),
    ("ki7", "本机网络接口的流量统计", [NET + "/端口与负载"], "in", None),
    ("ki7", "hosts文件里配了什么", [NET + "/基础配置"], "in", None),
    ("ki7", "系统配了代理吗", [NET + "/基础配置"], "in", None),
    ("ki7", "路由表是什么样的", [NET + "/基础配置"], "in", None),
    ("ki7", "默认路由走哪块网卡", [NET + "/基础配置"], "in", None),

    ("ki8", "做过防篡改检查吗", [SAFE], "in", None),
    ("ki8", "aide基线数据库是什么时候建的", [SAFE], "in", None),
    ("ki8", "系统文件完整性核查一下", [SAFE], "in", None),
    ("ki8", "除了aide还有什么完整性工具可选", [SAFE], "in", None),
    ("ki8", "有没有被植入rootkit", [SAFE + "/防rootkit"], "in", None),
    ("ki8", "chkrootkit的定时扫描配置了吗", [SAFE + "/防rootkit"], "in", None),
    ("ki8", "rkhunter装了没有", [SAFE + "/防rootkit"], "in", None),
    ("ki8", "内存驻留型rootkit怎么防范", [SAFE + "/防rootkit"], "in", None),
    ("ki8", "怎么检测无文件攻击", [SAFE + "/防rootkit"], "in", None),
    ("ki8", "防火墙开着吗，规则看一下", [SAFE + "/防火墙"], "in", None),
    ("ki8", "nftables服务状态怎么样", [SAFE + "/防火墙"], "in", None),
    ("ki8", "防火墙规则有什么优化建议", [SAFE + "/防火墙"], "in", None),
    ("ki8", "防火墙默认策略是drop吗", [SAFE + "/防火墙"], "in", None),
    ("ki8", "备份工具装了吗", [SAFE], "in", None),
    ("ki8", "备份方案有什么推荐的", [SAFE], "in", None),
    ("ki8", "有哪些备份软件可用", [SAFE], "in", None),
    ("ki8", "审计子系统在工作吗", [SAFE + "/行为审计"], "in", None),
    ("ki8", "auditctl的审计规则有哪些", [SAFE + "/行为审计"], "in", None),
    ("ki8", "ld.so.preload有没有被篡改", [SAFE + "/行为审计"], "in", None),
    ("ki8", "历史登录里有没有异常来源", [SAFE + "/行为审计"], "in", None),
    ("ki8", "last看一下最近的登录审计", [SAFE + "/行为审计"], "in", None),
    ("ki8", "cron定时任务里有没有可疑条目", [SAFE + "/行为审计"], "in", None),
    ("ki8", "审计记录有没有被清除的痕迹", [SAFE + "/行为审计"], "in", None),
    ("ki8", "查一下有没有入侵痕迹", [SAFE], "in", None),
    ("ki8", "做一次安全基线巡检", [SAFE], "in", None),
    ("ki8", "安全巡检应该定期做哪些项目", [SAFE], "in", None),
    ("ki8", "系统里有哪些setuid文件", [SAFE], "in", None),
    ("ki8", "敏感文件的访问控制有没有安全隐患", [SAFE], "in", None),
    ("ki8", "防病毒工具装了吗，clamav之类的", [SAFE], "in", None),
    ("ki8", "openssh的配置有没有不安全项", [SAFE], "in", None),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=None)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--filter", default="", help="substring filter on question")
    args = ap.parse_args()

    index = TreeIndex()
    cases = CASES
    if args.filter:
        cases = [c for c in cases if args.filter in c[1]]
    if args.limit:
        cases = cases[: args.limit]

    if args.model:
        import mysysinfo.config as cfg

        cfg.MODEL = args.model

    pkg_stats: dict[str, list] = {}
    path_total = domain_total = 0.0
    n = 0
    t_all = 0.0
    print(f"{'问题':<30} 期望 → 实得  域  分  耗时")
    for kid, q, expects, want_domain, want_leaf in cases:
        t0 = time.time()
        out = understand(q, index)
        dt = time.time() - t0
        t_all += dt
        n += 1
        st = pkg_stats.setdefault(kid, [0, 0.0])
        st[0] += 1
        domain_ok = out.domain == want_domain
        domain_total += 1.0 if domain_ok else 0.0
        ps = max((score_one(p.path, e) for p in out.paths for e in expects), default=0.0)
        path_total += ps
        st[1] += ps
        got = "、".join(f"{p.path}({p.conformity})" for p in out.paths[:2]) or "-"
        mark = "✓" if ps >= 0.99 else ("△" if ps > 0 else "✗")
        print(f"{mark} [{kid}] {q:<26} {'/'.join(expects[0].split('/')[1:]) if expects else ''} → {got}"
              f"  {out.domain} {ps:.1f} {dt:.1f}s", flush=True)
    print("-" * 100)
    for kid, (cnt, s) in pkg_stats.items():
        print(f"  [{kid}] {s:.1f}/{cnt} ({s / cnt * 100:.0f}%)")
    print(f"样本 {n}  路由命中 {path_total:.1f}/{n} ({path_total / n * 100:.0f}%)  "
          f"域判定 {domain_total:.0f}/{n} ({domain_total / n * 100:.0f}%)  平均 {t_all / n:.1f}s/问")
    return 0


if __name__ == "__main__":
    sys.exit(main())
