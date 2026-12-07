# DAC（自主访问控制）  
  
路径：pam-授权管理/权限模型/DAC  
定位：文件权限的基石——属主自决的 rwx 体系与特殊位  
来源：实测 TOOL:ls, chmod, chown, umask  
验证：2026-10-25  
  
## 基础模型  
  
- 每文件一份属主/属组/其他 × rwx（读/写/执行）；目录的 x=进入权  
- 判定顺序：uid 符属主→只看属主位；否则 gid 符属组→只看组位；否则其他位——**不叠加**  
- 工具：chmod（符号/八进制）、chown/chgrp、umask（新文件默认权限遮罩）  
  
## 历史实测（快照，勿作现状）
> 原分区：特殊位（实测样本）
快照日期：2026-10-25
  
| 位 | 效果 | 本机实例 |  
|---|---|---|  
| setuid | 执行期以**文件属主**身份运行 | /usr/bin/sudo、/usr/bin/passwd 均 `-rwsr-xr-x root` |  
| setgid | 执行期以属组运行；目录上=新文件继承组 | 常见协作目录 |  
| sticky | 目录内仅属主可删他人文件 | /tmp（1777） |  
  
- ⚠ setuid root 的二进制是提权面：审计 `find /usr -perm -4000`；配合包完整性（→ safe-安全）  
  
## 通用知识  
  
- root 不受 DAC 约束（CAP_DAC_OVERRIDE）；**组身份由登录注入**（→ ../账户/组 的 initgroups 时机）  
- 执行需同时满足：路径 x 权限 + 文件 x 位；脚本另受解释器与 noexec 挂载选项约束（→ bootup/05-init阶段/分区挂载）  
  
## 调查方法  
  
- `ls -l`、`stat <file>`（八进制全景）、`namei -l <path>`（逐目录穿透检查）  
