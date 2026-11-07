# 登录触发  
  
路径：pam-授权管理/登录触发  
定位：谁在何时拉起认证——触发点（授权程序）全景及其与 /etc/pam.d 的同名映射  
来源：实测 DIR:/etc/pam.d（41 份）；TOOL:loginctl, systemctl  
验证：2026-10-25  
  
## 核心映射规则  
  
**触发点 = 链接 libpam 的授权程序；/etc/pam.d/ 文件必须与程序同名**——login 程序读 pam.d/login，sddm 读 pam.d/sddm；无同名配置者落入 `other`（本机 other = 四阶段 pam_deny **全拒**，安全默认 ✓）。  
  
## 触发点四类  
  
| 类别 | 触发程序 | pam.d 配置 | 详见 |  
|---|---|---|---|  
| 图形环境 | sddm（→greeter→会话） | sddm / sddm-greeter / sddm-autologin / kde* | [图形环境/](图形环境/) |  
| 字符环境 | agetty → login | login / system-local-login | [字符环境/](字符环境/) |  
| 远程 | sshd | sshd / system-remote-login | [远程与提权/](远程与提权/) |  
| 提权/切换 | su / sudo / runuser | su / su-l / sudo / sudo-i / runuser* | [远程与提权/](远程与提权/) |  
  
另有自服务触发（passwd/chfn/chsh 改自身属性）与系统服务触发（crond/cups），归 [本机栈剖析/](../本机栈剖析/)。  
  
## 通用知识  
  
- 同一机器多触发点**各自独立走一遍 PAM**，配置互不影响（substack 引用除外）  
- 登录成功后的会话注册（logind/seat）是触发链的下一环 → bootup-系统启动/06-login阶段/会话管理  
