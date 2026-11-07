intent: 配置, 原理  
alias: USE标记, 编译开关  
keys: USE, package.use, CPU_FLAGS_X86, VIDEO_CARDS, USE_EXPAND, IUSE, useflag, equery uses  
route: make.conf 全变量→OS-基础信息/包管理/包管理配置; 某包最终 USE 查询→pkg-软件信息  
scope: 本节点回答：USE 展开链与逐包覆盖（profile 基线→make.conf→package.use 叠加、USE_EXPAND 家族、改 USE 后的重建方法、本机 5 文件实测）  
not: make.conf 全变量（→ 同目录/包管理配置）；某包最终 USE 查询（→ pkg-软件信息）  
