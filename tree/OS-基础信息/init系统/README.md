# init 系统  
  
路径：OS基础信息/init系统  
定位：systemd 的**静态配置与机制原理**（本次启动实况 → bootup-系统启动/init阶段）  
来源：实测 TOOL:systemctl --version/get-default/is-enabled/is-active, ps, DIR:/etc/systemd/, DIR:/usr/lib/systemd/system/  
验证：2026-10-24（2026-10-25 复核）  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- **systemd 260**（260.1），PID1：`/usr/lib/systemd/systemd --switched-root --system --deserialize=52 # splash`  
  - `# splash` 字面参数 = UKI cmdline 之谜的运行态印证（→ 引导器/systemd-boot）  
  - `--switched-root` + `--deserialize=52`：**initramfs 交棒痕迹**——前任（initramfs 期 systemd）switch_root 时 exec 新根的自己并传入序列化状态（痕迹解剖 → initramfs/用户端）  
- 编译特性（精编，全文见 systemctl --version）：  
  `+PAM -AUDIT -SELINUX -APPARMOR +IMA +IPE +SMACK +SECCOMP +KMOD +UTMP **-TPM2** -LIBCRYPTSETUP` + 加密栈 +GCRYPT/+OPENSSL、-BPF_FRAMEWORK/-BTF  
  - -TPM2：与固件无 TPM2 一致（→ 引导器/systemd-boot/安全启动）；-LIBCRYPTSETUP：不能原生管 LUKS  
- default target：**graphical.target**（sddm enabled+active，登录链条 → bootup/login阶段）  
- LSM 激活状态（SELinux/AppArmor 编译未激活）→ OS/内核/安全/访问控制  
  
## 子节点  
  
| 节点 | 职责 |  
|---|---|  
| [1号进程/kernel_parameters/](1号进程/kernel_parameters/) | 内核 → PID1 参数传递（cmdline 尾随、systemd.* 参数族） |  
| [1号进程/kernel_env/](1号进程/kernel_env/) | 内核 → PID1 环境传递；PID1/服务环境分层（environ 待 root 补测） |  
| [1号进程/启动服务/](1号进程/启动服务/) | **启动逻辑原理**：依赖事务/排序/并行/激活模式/拉起链 |  
| [1号进程/1号进程配置/](1号进程/1号进程配置/) | system.conf（PID1 自身）+ 配置家族归属表；本机全默认 |  
| [服务接口/服务单元/](服务接口/服务单元/) | service unit 构建规则（三段结构/Type/目录优先级） |  
| [服务接口/服务配置/](服务接口/服务配置/) | 影响 unit 的手段（enable/alias/drop-in/mask/环境/资源） |  
| [基础服务/](基础服务/) | *.target.wants 静态拉起的基础守护集（sysinit 32 项实测） |  
| [运行级别/](运行级别/) | target 层级、default.target 实测、runlevel 对照 |  
  
## 边界规则  
  
- 启动**原理**归 1号进程/启动服务；某次启动的编排/耗时/失败 → bootup-系统启动/init阶段  
- 登录会话（sddm/PAM/agetty）→ bootup-系统启动/login阶段  
- journal 运行态/磁盘占用 → health-系统健康/日志与报错  
- cmdline 全量与内核侧解读 → OS/内核/内核启动；LSM → OS/内核/安全/访问控制  
- 网络由 NetworkManager 管（networkd.conf 在位未用）→ net-网络；用户授权 → pam-授权管理  
