intent: 配置, 哪些  
alias: 内核参数, 启动参数, 抢占模型  
keys: cmdline, /proc/cmdline, PREEMPT, quiet, loglevel, EFI_STUB, HZ_300, mitigations  
route: bootloader 加载链→bootup-系统启动/02-bootloader阶段; initramfs 移交→OS-基础信息/initramfs  
scope: 本节点回答：内核自身启动形态（cmdline 实测与常用参数语义、PREEMPT 抢占模型、UKI 场景下的修改入口）  
not: bootloader 加载链（→ bootup-系统启动/02-bootloader阶段）；initramfs 移交（→ OS-基础信息/initramfs）  
