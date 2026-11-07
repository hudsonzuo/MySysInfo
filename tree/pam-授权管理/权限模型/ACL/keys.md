intent: 配置, 原理  
alias: 默认ACL, 三类身份不够用, 9个权限位, 属主属组其他, 单独授权, 指定用户权限, 同组进不去  
keys: getfacl, setfacl, mask, effective  
route: 基础 rwx→pam-授权管理/权限模型/DAC; 动作级授权→pam-授权管理/权限模型/polkit  
scope: 本节点回答：DAC 细化扩展（访问/默认两类条目、mask 限幅与 ls -l 误读坑、设置与排查法）  
not: 基础 rwx（→ 同目录/DAC）；动作级授权（→ 同目录/polkit）  
