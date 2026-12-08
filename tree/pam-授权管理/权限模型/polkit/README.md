# polkit  
  
路径：pam-授权管理/权限模型/polkit  
定位：图形/服务层的动作级授权代理——"这个动作允许谁做"，桌面弹密码框的幕后  
来源：实测 TOOL:systemctl, pkexec；DIR:/etc/polkit-1/rules.d/  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- polkit.service **active**；/etc/polkit-1/rules.d/ **空** → 纯默认规则集  
- 桌面双认证代理经 XDG autostart 拉起（polkit-kde 与 polkit-gnome 并存冗余，见 bootup/07-用户会话阶段/XDG自启动）  
  
## 机制三角  
  
```  
动作发起方（如 udisks2 挂载U盘）→ polkitd 评估 规则+会话身份 → 三态结论  
   yes（直接做）/ no（拒绝）/ auth_admin|auth_self（弹框验密后再说）  
```  
  
- **动作（Action）**：org.fd.udisks2.filesystem-mount 式的 ID 清单（`pkaction`）  
- **授权者**：激活的本地会话（active seat，来自 logind）常获优惠——**远程/SSH 会话默认不享受**，故 SSH 里挂U盘要密  
- **规则层级**：/etc/polkit-1/rules.d/*.rules（JS 语法）> 发行版 /usr/share 默认  
  
## 调查方法  
  
- `pkaction --verbose --action-id <id>`（看默认策略）  
- 弹框失败排查：`systemctl status polkit` + 认证代理是否在跑（代理缺失=无从弹框）  
- 临时以 root 跑：`pkexec <cmd>`（走 polkit 认证，非 sudo）  
  
## 交叉  
  
- 电源动作授权（logind 委托 polkit）→ bootup/06-login阶段/会话管理；U盘挂载场景 → bootup/07-用户会话阶段/外设  
