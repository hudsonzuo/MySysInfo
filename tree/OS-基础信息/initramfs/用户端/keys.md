intent: 原理  
alias: switch_root, initramfs交棒, 切根, initrd用户态  
keys: /init, switch_root, deserialize, /run/initramfs, dracut-shutdown, root=  
route: dracut 生成→OS-基础信息/initramfs; 内核装载→OS-基础信息/initramfs/内核端; 时序排障→bootup-系统启动/04-initramfs阶段  
scope: 本节点回答：initramfs 内 /init 的运行行为与对后续系统的影响（挂真根、switch_root 交棒痕迹解剖、/run 通道、关机回炉对称性）  
not: dracut 生成（→ 同目录/../README 即 OS-基础信息/initramfs）；内核装载（→ 同目录/内核端）；时序排障（→ bootup-系统启动/04-initramfs阶段）  
