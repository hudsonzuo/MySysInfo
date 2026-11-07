# 1号进程  
  
路径：OS基础信息/init系统/1号进程  
定位：PID1（systemd）自身——它怎么被启动、怎么拉起别人、怎么配置自己  
  
## 子节点  
  
- [kernel_parameters/](kernel_parameters/) — 内核 → PID1 的参数传递（cmdline 尾随、systemd.* 参数族）  
- [kernel_env/](kernel_env/) — 内核 → PID1 的环境传递；PID1/服务环境分层  
- [启动服务/](启动服务/) — 启动逻辑原理：依赖事务、排序并行、激活模式、target 拉起链  
- [1号进程配置/](1号进程配置/) — system.conf（PID1 自身）+ /etc/systemd/*.conf 家族归属  
  
## 边界  
  
服务（unit）的构建与调校 → [../服务接口/](../服务接口/)；基础守护清单 → [../基础服务/](../基础服务/)；本次启动实况 → bootup-系统启动/init阶段  
