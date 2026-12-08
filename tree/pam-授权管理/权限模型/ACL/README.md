# ACL（访问控制列表）  
  
路径：pam-授权管理/权限模型/ACL  
定位：DAC 的细化扩展——为任意用户/组单独授权，突破三类身份（属主/属组/其他，即 9 个权限位）的表达限制  
来源：实测 TOOL:getfacl, setfacl  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- getfacl/setfacl 可用；文件系统默认挂载支持 acl（ext4 默认开启）  
  
## 通用知识  
  
- **两类条目**：访问 ACL（本对象）+ 默认 ACL（目录，新生成子对象自动继承）  
- **关键角色 mask**：限幅条目——额外授权的实际生效上限 = mask 与条目位与；`ls -l` 的组位显示的其实是 **mask**（有 ACL 时），勿误读  
- 设置：`setfacl -m u:<user>:rw <file>`（按用户）、`-m g:<g>:r`、`-d -m g:team:rwX <dir>`（默认）  
- 查看：`getfacl <file>`；移除：`setfacl -x/-b`  
  
## 与 DAC/其他层关系  
  
- ACL 是 DAC 组位的超集扩展，判定顺序仍先属主；cp -p / tar 需注意保留（--acls）  
- 需要动作级（非对象级）授权时 → polkit/；命令级 → sudo/  
  
## 调查方法  
  
- `getfacl <file>`；排查"同组仍进不去"先看 mask 与 effective 注释行  
