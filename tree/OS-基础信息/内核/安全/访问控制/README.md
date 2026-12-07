# 访问控制  
  
路径：OS基础信息/内核/安全/访问控制  
来源：实测 FILE:/sys/kernel/security/lsm, /proc/config.gz  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
- 活动栈：`lockdown,capability,landlock,yama,bpf,ima,evm`  
- SELinux=y、AppArmor=y 已编译但**未激活**（需 cmdline lsm= 或策略包，见 health/安全状况）  
- capability：root 能力分割（运行时授权应用见 pam/权限模型）  
- landlock：无特权沙箱，应用可自用  
- yama：ptrace_scope=1（仅父进程可 ptrace）  
- seccomp=SECCOMP_FILTER=y：系统调用过滤（systemd 每服务默认启用）  
  
## 通用知识  
  
- LSM 顺序即裁定顺序；改 cmdline `lsm=` 可调整  
- 容器安全 = namespaces + cgroups + seccomp 三件套（见 内置功能）  
