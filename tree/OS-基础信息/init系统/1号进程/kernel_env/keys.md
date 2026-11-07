intent: 哪些, 配置  
alias: 环境分层, PID1环境, systemd环境  
keys: /proc/1/environ, DefaultEnvironment, system-environment-generators  
route: 服务单元内环境配置→OS-基础信息/init系统/服务接口/服务配置; cmdline 参数族→OS-基础信息/init系统/1号进程/kernel_parameters  
scope: 本节点回答：内核→PID1 的环境传递（envp 基本为空、deserialize 句柄语义）与 PID1/生成器/服务三层环境分层排查法  
not: 服务单元内环境配置（→ 同目录/../../服务接口/服务配置）；cmdline 参数族（→ 同目录/kernel_parameters）  
