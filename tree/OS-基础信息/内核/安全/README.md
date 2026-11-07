# 内核安全  
  
路径：OS基础信息/内核/安全  
来源：实测 FILE:/proc/config.gz, FILE:/sys/kernel/security/lsm  
验证：2026-10-24  
  
## 子节点  
  
- [访问控制/](访问控制/) — LSM 活动、seccomp、landlock  
- [攻击面削减/](攻击面削减/) — lockdown、dmesg_restrict、模块签名、缓解措施开关  
- [加解密/](加解密/) — crypto API、签名密钥、IMA/EVM  
- [自身加固/](自身加固/) — 栈保护/FORTIFY/KASLR 等编译加固  
  
## 当前环境基线  
  
- **活动 LSM**：`lockdown,capability,landlock,yama,bpf,ima,evm`  
- SELinux、AppArmor **已编译未激活**（不在 LSM 列表，无策略）  
- 模块签名强制（SIG_FORCE=y）；运行态安全数值见 配置变量  
- 运维侧安全（aide/nftables/审计）→ safe-安全  
