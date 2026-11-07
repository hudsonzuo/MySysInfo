# kernel_parameters（内核 → PID1 的参数传递）  
  
路径：OS基础信息/init系统/1号进程/kernel_parameters  
来源：实测 FILE:/proc/cmdline, FILE:/proc/1/cmdline；文档 man systemd(1) 260.1、man kernel-command-line(7)  
验证：2026-10-25  
  
## 传递链（本机）  
  
```  
UKI .cmdline 段（逐字） → 内核 /proc/cmdline → initramfs(dracut) → switch_root → PID1  
```  
  
- /proc/cmdline 实测：`# quiet splash systemd.machine_id=39a471c9…`  
  - `#` 为**字面参数**非注释（/etc/kernel/cmdline 被逐字打进 UKI，见 引导器/systemd-boot 的 UKI 组装链）；内核忽略未知参数  
- /proc/1/cmdline 实测：`/usr/lib/systemd/systemd --switched-root --system --deserialize=52 # splash`  
  - `# splash` 尾随附着 = cmdline 尾部传给 PID1 的实证  
  - `--switched-root`：initramfs 移交标记；`--deserialize=52`：前任管理器序列化状态句柄（详析 → initramfs/用户端）  
  
## systemd 识别的内核参数族（据本机 man 260.1：systemd(1)·KERNEL COMMAND LINE + kernel-command-line(7)）  
  
解析来源：裸机从 /proc/cmdline；容器内则从 PID1 自身 argv。逐族精选：  
  
| 族 | 参数 | 说明 |  
|---|---|---|  
| 启动 target | `systemd.unit=` / `rd.systemd.unit=`；兼容别名 rescue/emergency、single/s/S/1、`-b` | 换启动单元（默认 default.target）；rd. 前缀仅 initramfs 期有效 |  
| PID1 行为 | `systemd.dump_core`、`crash_chvt`、`crash_shell`、`crash_action=`(freeze/reboot/poweroff)、`confirm_spawn`、`service_watchdogs=`、`show_status` | PID1 崩溃处置/逐服务确认/看门狗开关/启动状态显示 |  
| PID1 日志 | `systemd.log_target=` / `log_level=` / `log_color` 等（等价 $SYSTEMD_LOG_*）；**quiet / debug**（内核与 systemd 共识参数） | 本机 cmdline 的 `quiet` 即双消费实证 |  
| 标识/环境/凭据 | `systemd.machine_id=`、`setenv=`、`set_credential(_binary)=`、`import_credentials=` | **machine_id 本机 cmdline 实测在用**（UKI 链按 entry token=machine_id 注入） |  
| 生成器族 | `systemd.mask=` / `wants=`（debug-generator）、`debug_shell`（tty9）、`break=`(≥258)、`systemd.run=`（run-generator） | 免改盘的临时屏蔽/拉起/调试，下次启动失效 |  
| 启动模式 | `systemd.volatile=`（true/state/overlay 无状态启动） | root 变 tmpfs/overlay 的实验模式 |  
| 子系统消费 | `systemd.journald.forward_to_*`、`udev.*`、`net.ifnames=`、`vconsole.*`、`locale.*`、`fsck.mode=` | 各自守护消费，详对应 man |  
| **非 systemd** | `init=`、`root=`、`rd.*`（dracut） | `init=` 是**内核参数**（内核挑 PID1 映像），非 systemd 识别；全量 → OS/内核/内核启动 |  
  
## 边界  
  
- cmdline 全量清单与内核侧解读 → OS/内核/内核启动  
- cmdline 怎么打进 UKI → 引导器/systemd-boot  
