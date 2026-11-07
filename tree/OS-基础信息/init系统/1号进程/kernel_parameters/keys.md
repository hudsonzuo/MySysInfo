intent: 哪些, 配置  
alias: systemd内核参数, PID1参数, 启动target参数  
keys: /proc/1/cmdline, systemd.unit, rd.systemd.unit, systemd.mask, systemd.run, quiet, deserialize  
route: cmdline 全量与内核侧解读→OS-基础信息/内核/内核启动; 参数如何打进 UKI→OS-基础信息/引导器/systemd-boot  
scope: 本节点回答：内核→PID1 的参数传递（cmdline 尾随实证、systemd.* 参数族逐类语义、rd. 前缀与生成器族的免改盘调试法）  
not: cmdline 全量与内核侧解读（→ OS-基础信息/内核/内核启动）；参数如何打进 UKI（→ OS-基础信息/引导器/systemd-boot）  
