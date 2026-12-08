# 孤儿进程收容  
  
路径：health-系统健康/孤儿进程收容  
定位：父进程先退之后——孤儿的再父化（re-parent）与僵尸的回收（wait），systemd 的双层收容体系  
来源：实测 TOOL:ps, loginctl；FILE:/etc/systemd/logind.conf  
验证：2026-10-26  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-26
  
- **僵尸数 0**（`ps -eo stat | grep -c '^Z'`）——干净  
- PID1（systemd）直管守护进程一批：logind、NetworkManager、wpa_supplicant、sddm、ollama、dbus-daemon、udevd…（PPID=1）  
- **session 3 class=manager**（loginctl 实测）= user@1000 用户管理器实例——登出后用户进程的收容所（logind.conf 未设 KillUserProcesses → 默认 **no**，不杀登出进程）  
  
## 通用知识  
  
- **两概念分清**：  
  - **孤儿**（orphan）：父先退 → 内核把子**再父化**给 PID 1（或最近的 subreaper）→ 继续活  
  - **僵尸**（zombie，`Z` 态）：子已退但父不 wait → 只剩占位符等收尸；**杀父即解**（父死后孤儿化→PID1 代为 wait）  
- **systemd 双层收容**：系统层 PID1 收容系统孤儿；用户层 user@UID 管理器收容会话孤儿（本机 session 3 即此）——"关了终端程序还在"通常就是被用户管理器收容了  
- **subreaper**：`prctl(PR_SET_CHILD_SUBREAPER)` 让进程树中间层也能收容（容器/服务封装常用）  
- 守护化老传统 double-fork + setsid 的目的就是主动孤儿化让 PID1 收养（systemd 时代已不必要，Type=simple 即可）  
  
## 调查方法  
  
- 僵尸：`ps -eo pid,ppid,stat,comm | awk '$3 ~ /^Z/'`；堆积→查其父为何不 wait  
- 孤儿归属：`ps -o ppid= -p <pid>` 沿 PPID 上溯（落在 1 = 系统，落在 user@1000 = 用户层）  
- 收容后清理：`systemctl --user stop <unit>` 或 loginctl terminate-session  
  
## 判定示例  
  
- "程序关了进程还在" → 本节点（收容机制，正常现象）；"僵尸一堆" → 本节点（父 bug）  
  
## 交叉  
  
- 进程机制本体（0/1/2 号骨架）→ bootup-系统启动/03-内核阶段/进程管理；KillUserProcesses/linger → 06-login阶段/会话管理  
