intent: 哪些, 状态  
alias: 编译加固, 栈保护, canary保护, 内核加固  
keys: STACKPROTECTOR, FORTIFY_SOURCE, KASLR, HARDENED_USERCOPY, INIT_ON_ALLOC, SLAB_FREELIST  
route: 运行时开关类加固→OS-基础信息/内核/安全/攻击面削减; 激活时序验证→bootup-系统启动/03-内核阶段/安全管理  
scope: 本节点回答：内核编译期加固清单（栈保护/FORTIFY/分配清零/堆随机化/KASLR 本机实测全就位）与生效观测方法  
not: 运行时开关类加固（→ 同目录/攻击面削减）；激活时序验证（→ bootup-系统启动/03-内核阶段/安全管理）  
