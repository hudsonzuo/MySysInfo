intent: 配置, 哪些  
alias: dist-kernel生成链, 编译选项, 内核选项  
keys: /proc/config.gz, zcat, CONFIG, IKCONFIG, gentoo-kernel, savedconfig, config.gz  
route: =m 清单→OS-基础信息/内核/内核模块; =y 清单→OS-基础信息/内核/内置功能  
scope: 本节点回答：内核 build 配置全景（config.gz 读取方法、单项 CONFIG_XXX 查询、dist-kernel 生成链与定制路径）  
not: 问内核版本用 uname -r / /proc/version（直接来源，勿在配置里 grep 版本）；=m 清单（→ 同目录/内核模块）；=y 清单（→ 同目录/内置功能）  
