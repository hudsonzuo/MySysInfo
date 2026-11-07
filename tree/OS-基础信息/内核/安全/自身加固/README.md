# 自身加固  
  
路径：OS基础信息/内核/安全/自身加固  
来源：实测 /proc/config.gz  
验证：2026-10-24  
  
编译期加固项，本机全部就位：  
  
| 项 | 值 | 作用 |  
|---|---|---|  
| STACKPROTECTOR_STRONG | y | 栈溢出金丝雀 |  
| FORTIFY_SOURCE | y | 常见内存函数边界检查 |  
| HARDENED_USERCOPY（DEFAULT_ON） | y | copy_to/from_user 边界校验 |  
| INIT_ON_ALLOC_DEFAULT_ON | y | 分配即清零（防信息残留） |  
| SLAB_FREELIST_RANDOM / HARDENED | y | 堆布局随机化/指针混淆 |  
| BUG_ON_DATA_CORRUPTION | y | 检测到损坏即 panic |  
| RANDOMIZE_BASE / RANDOMIZE_MEMORY | y | KASLR（内核/内存布局随机） |  
| MITIGATION_PAGE_TABLE_ISOLATION 等 | y | 见 攻击面削减 |  
  
## 通用知识  
  
- 观测加固生效：`dmesg | grep -iE 'kaslr|stack'`、/sys/kernel/security/*  
- 进一步：GCC_PLUGINS(randstruct)、REFCOUNT_FULL 属更强加固，dist-kernel 未全开  
