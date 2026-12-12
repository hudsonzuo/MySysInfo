# 内核  
  
路径：OS基础信息/内核  
定位：**静态配置数据**（动态运行数据 → bootup-系统启动/设备信息）  
来源：实测 FILE:/proc/config.gz, TOOL:sysctl, DIR:/sys, modinfo
验证：2026-10-24  
  
只关注 linux 内核（本机 6.18.38-gentoo-dist，dist-kernel，2026-07-20 构建，gentoo-kernel ebuild）。  
  
## 子节点  
  
| 节点 | 职责 |  
|---|---|  
| [内核配置/](内核配置/) | build 选项全景：config.gz 怎么读、dist-kernel 生成链 |  
| [内置功能/](内置功能/) | =y 功能清单（调度/内存/FS/网络栈/容器/可观测），"内核支持X吗" |  
| [配置变量/](配置变量/) | sysctl 机制与持久化（sysctl.d） |  
| [内核模块/](内核模块/) | 内核配置的 =m 模块清单（4716 项，按功能类型）；签名与加载机制 |  
| [内核启动/](内核启动/) | cmdline、PREEMPT 模型、initramfs 移交 |  
| [本机驱动/](本机驱动/) | 本机硬件→驱动绑定表 |  
| [性能优化/](性能优化/) | 调优项：governor/swappiness/IO调度 |  
| [安全/](安全/) | 访问控制、攻击面削减、加解密、自身加固 |  
  
## 边界规则  
  
- 机制归本节点，**开机编排**（modules-load.d、modprobe.d、systemd-modules-load）归 bootup/init阶段  
- **运行态读数**（电源/温度/RTC/DRM 当前模式/input 事件）归 bootup/设备信息  
  
## 常用判定示例  
  
- "支持NTFS吗" → 内置功能（CONFIG_NTFS3_FS=m）+ pkg/软件信息（ntfs3g）  
- "键盘/鼠标无反应" → bootup/设备信息/input + TOOL:evtest  
- "显示器分辨率" → bootup/设备信息/DRM + bootup/用户应用配置/显示设置  
- "电源管理" → bootup/设备信息/电源，TOOL:acpi/upower  
- "RTC时钟" → bootup/设备信息/RTC，TOOL:hwclock（RTC=UTC，见 floor/硬件/主板）  
