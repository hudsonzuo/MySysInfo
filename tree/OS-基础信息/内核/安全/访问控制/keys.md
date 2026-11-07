intent: 哪些, 状态  
alias: 强制访问控制, 沙箱  
keys: LSM, landlock, yama, seccomp, capability, ptrace_scope, SELinux, AppArmor, MAC  
route: 激活时序验证→bootup-系统启动/03-内核阶段/安全管理  
scope: 本节点回答：内核访问控制（活动 LSM 栈实测、SELinux/AppArmor 编译未激活状态、seccomp/yama/landlock 语义）  
not: 运维侧权限模型（sudo/polkit → pam-授权管理/权限模型）；激活时序验证（→ bootup-系统启动/03-内核阶段/安全管理）  
