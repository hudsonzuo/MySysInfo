# 攻击面削减  
  
路径：OS基础信息/内核/安全/攻击面削减  
来源：实测 /proc/config.gz, TOOL:sysctl  
验证：2026-10-24  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
| 项 | 状态 |  
|---|---|  
| 模块签名强制 | ✓ CONFIG_MODULE_SIG_FORCE=y（SHA512，全模块签名） |  
| lockdown LSM | 已编译且在活动栈；因 Secure Boot 关闭未真正锁死（[none]） |  
| dmesg_restrict | =1（非特权不可读内核日志） |  
| kptr_restrict | **=0**（内核指针暴露，建议 1/2） |  
| unprivileged_bpf_disabled | =2（非特权 eBPF 不可逆禁用） |  
| CPU 漏洞缓解 | **全开**：KPTI/RETPOLINE/IBPB/IBRS/SRSO/SLS/GDS/RFDS/SPECTRE_BHI/MDS/TAA（MITIGATION_* =y） |  
| UMIP | =y |  
| X86_UMIP/USER_NS | USER_NS=y（无 unprivileged_userns_clone sysctl → 未限） |  
  
## 加固建议（待办）  
  
- kptr_restrict=1、dmesg 已好；如不用容器可限 USER_NS  
- 开 Secure Boot + lockdown 完整链（见 OS/引导器/systemd-boot/安全启动）  
