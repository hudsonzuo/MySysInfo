# 基础服务    
    
路径：OS基础信息/init系统/基础服务    
来源：实测 DIR:/usr/lib/systemd/system/{sysinit,sockets,timers}.target.wants/    
验证：2026-10-25    
    
定义：由 /usr/lib/systemd/system/*.target（包安装层）静态拉起的**基础守护集**——系统成立所需，区别于用户层（default.target.wants/ollama）与自建（basic.target.wants/nftables-load）。    
    
## 历史实测（快照，勿作现状）
> 原分区：sysinit.target.wants（32 项实测，按职能分组）
快照日期：2026-10-25
    
| 职能 | 服务 |    
|---|---|    
| 日志 | **systemd-journald**、journal-catalog-update、journal-flush |    
| 设备 | **systemd-udevd** + udev-trigger、kmod-static-nodes、hwdb-update |    
| 早期配置 | systemd-sysctl（sysctl.d，联动 OS/内核/配置变量）、systemd-binfmt、ldconfig、sysusers、tmpfiles-setup×3 |    
| 内核模块 | systemd-modules-load（开机模块编排 → bootup/init阶段） |    
| 挂载 | hugepages/mqueue/fuse-connections/config/debug/tracing + binfmt_misc automount |    
| 杂项 | random-seed、boot-random-seed、machine-id-commit、firstboot、hibernate-clear、ask-password-console.path、update-utmp、update-done、repart、**dracut-shutdown**（关机回 initramfs 清理） |    
    
## 历史实测（快照，勿作现状）
> 原分区：sockets.target.wants（19 项实测）
快照日期：2026-10-25
    
- **dbus.socket** + systemd 全家按需激活 socket：journald×3（socket/dev-log/journalctl）、logind-varlink、coredump、hostnamed、machined、creds、udevd×3、repart、sysext…    
- 即"按需激活"原则的实例库（原理 → [1号进程/启动服务/](../1号进程/启动服务/)）    
    
## timers.target.wants    
    
- systemd-tmpfiles-clean.timer（唯一；其余 timer 属各包/用户层）    
    
## 边界  
  
- basic.target.wants（/usr 层）实测为**空**——基础性全部下沉到 sysinit/sockets/timers  
- 服务运行态/失败排查 → bootup-系统启动/init阶段 与 health-系统健康  
  
## 运行态清单工具（v1.2 补，D4'/D6 树数据补课）  
  
- 系统级运行中服务：`systemctl list-units --type=service --state=running --no-pager`  
- 用户级运行中服务：`systemctl --user list-units --type=service --state=running --no-pager`  
- 失败服务：`systemctl --failed --no-pager`（深入排查 → health-系统健康）  
