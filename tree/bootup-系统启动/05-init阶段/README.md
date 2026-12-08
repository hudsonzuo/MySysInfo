# init 阶段（/sbin/init → systemd）  
  
路径：bootup-系统启动/05-init阶段  
定位：1 号进程建立用户空间：分区挂载、系统级基础配置、内核模块、unit 编排  
来源：实测 FILE:/etc/fstab, /etc/hostname, /etc/locale.conf, /etc/adjtime；DIR:/etc/systemd, /lib/modules, modules-load.d, modprobe.d；TOOL:systemctl, journalctl  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
### 分区挂载（fstab）  
  
`/etc/fstab`（**注意：用 /dev/sdX 设备名而非 UUID，盘序变化有风险**）：  
  
```  
/dev/sda1  /efi   vfat  uid=0,gid=0,fmask=0077,dmask=0077  0 2  
/dev/sda2  none   swap  sw                             0 0  
/dev/sda3  /      ext4  defaults,noatime               0 1  
```  
  
- sdb1（466G 数据盘）**不在 fstab** → 不会自动挂载  
- "分区都自动挂载了吗"判定为：系统启动/init阶段/分区挂载/mount参数  
  
### systemd 参数  
  
- 本机 = **systemd 260**（+PAM -AUDIT -SELINUX -TPM2）  
- default.target = **graphical.target**（`systemctl get-default` 实测）  
- sddm.service enabled（`DIR:/etc/systemd` 下实测）  
  
### 用户态基础配置  
  
- /etc/hostname=zhentu；locale.conf: LANG=zh_CN.UTF-8  
- /etc/localtime → Asia/Shanghai；RTC=UTC（/etc/adjtime）  
- "时区怎么配置"判定为：系统启动/init阶段/用户态基础配置/时区，TOOL:timedatectl  
  
### 内核模块  
  
- 按需自动加载为主（udev），本机 124 个已加载  
- DIR:/lib/modules/6.18.38-gentoo-dist/（modules.dep 等）  
- 强制清单 modules-load.d；参数/黑名单/别名 modprobe.d  
- 服务：systemd-modules-load.service；日志 `journalctl -b -u systemd-modules-load.service`；依赖 `depmod -nv`  
  
### systemd unit  
  
- 类型：service/socket/target/device/mount/automount/swap/timer/path/slice/scope  
- TOOL:systemctl、journalctl -u <unit>  
  
## 子节点  
  
- [分区挂载/](分区挂载/) — fstab、实际挂载态、systemd 的 .mount/.swap 接管  
- [用户态基础配置/](用户态基础配置/) — hostname、locale、时区、RTC（⚠ NTP 未同步待办）  
- [内核模块加载/](内核模块加载/) — modules-load.d（本机空，全靠 udev）、modprobe.d 参数与黑名单  
- [unit编排/](unit编排/) — target 层级、enabled 清单、generator、启动链分析  
- [网络拉起/](网络拉起/) — NM 状态机、DHCP、dhcpcd 并存（空转）、DNS 落地方式  
  
## 交叉  
  
- systemd 配置面（静态）→ OS-基础信息/init系统；服务运行态监控 → health-系统健康  
- 上一阶段 → 04-initramfs阶段；下一阶段 → 06-login阶段  
