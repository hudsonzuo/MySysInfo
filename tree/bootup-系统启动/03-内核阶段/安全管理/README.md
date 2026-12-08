# 安全管理  
  
路径：bootup-系统启动/03-内核阶段/安全管理  
定位：内核期各安全机制的**激活时序**与运行态验证（静态加固配置清单 → OS-基础信息/内核/安全；运维侧审计 → safe-安全）  
来源：实测 FILE:/sys/kernel/security/lsm, /proc/sys/kernel/*_restrict；DIR:/sys/kernel/security  
验证：2026-10-25（框架节点，待逐级充实）  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 活动 LSM（/sys/kernel/security/lsm）：`lockdown,capability,landlock,yama,bpf,ima,evm`（与 OS/内核/安全 基线一致）  
- /sys/kernel/security/ 下就绪子系统：`lsm lockdown integrity ima evm`  
- 运行态 restrict：dmesg_restrict=0、kptr_restrict=0（⚠ 均未收紧）  
  
## 通用知识  
  
- **启动时序**（大致先后，随版本有变）：  
  1. **KASLR**——内核解压重定位即生效（物理/虚拟地址随机化）  
  2. **早期 LSM**（capability 等）——start_kernel 早期初始化  
  3. **完整性链**：UEFI Secure Boot → shim → lockdown（本机 SB off，lockdown 未进入完整性模式）  
  4. **模块签名强制**（本机 SIG_FORCE=y，initramfs 后即拦截未签名模块）  
  5. **IMA/EVM** 密钥就绪、运行时度量  
- **运行态开关**：`/sys/kernel/security/lockdown`（查看/进入模式）、`sysctl kernel.*_restrict` 系列  
- 各机制"编译了"≠"激活了"，**以运行态读数为准**（本节点职责）  
  
## 调查方法  
  
- `cat /sys/kernel/security/lsm`；`cat /sys/kernel/security/lockdown`  
- `dmesg | grep -iE 'lockdown|ima|evm|lsm'`（dmesg_restrict=0 时免 root 可读）  
- 静态 CONFIG 佐证 → /proc/config.gz（见 OS/内核/内核配置）  
  
## 交叉  
  
- 访问控制/攻击面削减/加解密/编译加固（静态）→ OS/内核/安全 各子节点  
- 审计/防篡改/防火墙（运维侧）→ safe-安全  
