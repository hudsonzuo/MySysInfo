# MAC（强制访问控制）  
  
路径：pam-授权管理/权限模型/MAC  
定位：由系统策略（非属主自决）强制的访问控制——DAC 之上的第二道闸（**本机未启用**）  
来源：实测 FILE:/sys/kernel/security/lsm；FILE:/proc/config.gz  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- **SELinux、AppArmor 均未启用**：活动 LSM 列表 `lockdown,capability,landlock,yama,bpf,ima,evm` 不含二者  
- 两者编译状况与基线 → OS-基础信息/内核/安全/访问控制  
- 在用的小型 MAC 类机制：**landlock**（进程自限，无需策略）、**yama**（ptrace 限制）  
  
## 通用知识（两主流对比）  
  
| | SELinux | AppArmor |  
|---|---|---|  
| 标记对象 | inode 级标签（label） | 路径 profile |  
| 策略粒度 | 极细，学习曲线陡 | 按程序白名单，上手快 |  
| 发行版 | Fedora/RHEL 系 | Ubuntu/SUSE 系 |  
| Gentoo 现状 | 可装（sec-policy/selinux-*） | 可装（apparmor profile） |  
  
- 启用路径：内核配置 + 引导参数（lsm= 追加）+ 策略包 + autorelabel——属"重装级"变更（→ tree 根 范围边界：界外）  
- IMA/EVM（完整性度量，已在 LSM 列表）是 MAC 的近亲，聚焦文件完整性而非访问控制  
  
## 判定示例  
  
- "为什么 SELinux 拒绝了 X" → 本机不适用（未启用），先核对 LSM 列表再谈排查  
