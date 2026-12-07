# 日志与报错  
  
路径：health-系统健康/日志与报错  
定位：journal 为主的错误监测与归因（启动时间线视角 → bootup/README）  
来源：实测 TOOL:journalctl, coredumpctl；FILE:/etc/systemd/journald.conf  
验证：2026-10-25  
  
## 查询四路  
  
```  
journalctl -p 3 -b            # 本次启动 error 及以上  
journalctl -p 3 --since -1w   # 时间窗  
journalctl -u <unit>          # 按服务  
journalctl --disk-usage       # 日志占用（→ 磁盘空间/）  
```  

- journald 持久化已启用（/var/log/journal），当前占用 **3.0G**  
- 崩溃转储：`coredumpctl list/info <pid>`  
- **/var/log 下最大的日志文件**（问"最大文件是哪个"的专用命令）：`ls -lhS /var/log`（-S 按大小降序，首行即最大；root 属主文件只可见文件名不可读内容）；例：`ls -lhS /var/log | head -n 5`；**勿用裸 du（扫当前目录且口径是目录非文件）**
  
## 历史实测（快照，勿作现状）
> 原分区：本机 error 清单（2026-10-25 实测复核）
快照日期：2026-10-25
  
| # | 条目 | 定性 |  
|---|---|---|  
| 1 | `usbhid 1-7:1.2: couldn't find an input interrupt endpoint` | USB 设备探测警告，无害（Rapoo 接收器类） |  
| 2 | `sddm-helper: gkr-pam: unable to locate daemon control file` | gnome-keyring 未随会话起，机制详解 → pam-授权管理/本机栈剖析/报错案例.md |  
| 3 | `systemd-coredump: elfutils disabled` + drkonqi-coredum 转储 | systemd 编译 -ELFUTILS，崩溃解析受限；drkonqi 崩溃本体低危 |  
  
另录一条**审计样例**（10-24）：`sudo: aing : command not allowed ; COMMAND=/usr/sbin/lshw`——sudoers 拒绝记录，排错范式 → pam-授权管理/权限模型/sudo。  
  
## 已知优化点  
  
- journal 3.0G → journald.conf 设 `SystemMaxUse=500M` 后 `systemctl restart systemd-journald`（待办）  
  
## 子节点规划（待建）  
  
- journald配置/ — 持久化、限额、转发  
  
## 交叉  
  
- 服务级排错 → bootup/05-init阶段/unit编排；gkr 案例 → pam/本机栈剖析  
