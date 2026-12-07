# 进程管理  
  
路径：bootup-系统启动/03-内核阶段/进程管理  
定位：内核期进程骨架的建立（0/1/2 号进程）+ 调度与 cgroup 运行态（PREEMPT 等静态模型 → OS-基础信息/内核）  
来源：实测 TOOL:ps, pstree；FILE:/proc/sched  
验证：2026-10-25（框架节点，待逐级充实）  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
```  
PID  PPID  COMMAND  
1    0     systemd      ← 1 号进程（kthread 内核态创建后 exec /sbin/init）  
2    0     kthreadd     ← 内核线程总祖  
3+   2     pool_workqueue_release / kworker/R-rcu_gp / …  
```  
  
- 进程总数：359（`ps -e`）  
- 抢占模型：PREEMPT_DYNAMIC（full），见 OS/内核/内核启动  
  
## 通用知识  
  
- **启动时序**：引导 CPU 从 start_kernel 末尾按序生成——**0 号 idle**（每 CPU 一个，调度空闲时驻留）→ **1 号 init**（内核态创建，exec 后成为用户空间祖先）→ **2 号 kthreadd**（其余内核线程的父，PPID=0 的仅有这三类）  
- **调度类**（优先级从高到低）：stop → deadline → rt（SCHED_FIFO/RR）→ fair（CFS/EEVDF）→ idle  
- **cgroup**：systemd 将每个 unit 放入 cgroup 层级（.slice 分层），实现资源管控（CPU/内存/IO）  
- 抢占模型 PREEMPT_DYNAMIC：启动时可用 `preempt=` 在 full/voluntary 间切换  
  
## 调查方法  
  
- 骨架：`ps -eo pid,ppid,comm --sort=pid | head`；树：`pstree -p`  
- 调度：`/proc/sched_debug`、`chrt`/`renice`；cgroup：`systemd-cgtop`、`cat /proc/<pid>/cgroup`  
  
## 交叉  
  
- PREEMPT/cmdline（静态）→ OS/内核/内核启动；systemd 单元编排 → 05-init阶段  
- 负载/进程数持续监控 → health-系统健康  
