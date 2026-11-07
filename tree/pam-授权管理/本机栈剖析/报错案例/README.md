# PAM 报错案例  
  
路径：pam-授权管理/本机栈剖析/报错案例  
来源：实测 journalctl（2026-10-24）  
验证：2026-10-25  
  
## 案例：gkr-pam: unable to locate daemon control file  
  
- 现象：登录时 sddm 栈里 `pam_gnome_keyring.so` 报此错  
- 机理：该模块想把登录密码移交给 gnome-keyring 守护进程解锁密钥环，但**守护进程未随会话启动**，找不到控制文件（~/.cache/keyring 控制套接字），移交失败  
- 影响：不影响登录本身（session 行 optional 性质）；密钥环不自动解锁，相关应用会二次要密  
- 处置选项：  
  1. 不用 gnome-keyring（本机 KDE 生态）→ 从 sddm 栈移除 gkr 行，留 kwallet 行即可  
  2. 要用 → 让 gnome-keyring 随会话启动（XDG autostart 已有 gnome-keyring-* 三项，见 bootup-系统启动/07-用户会话阶段/XDG自启动）  
  
## 排错通法  
  
1. 定位报错来源：`journalctl -b | grep -i pam`（带时间与进程）  
2. 找到对应栈：报错进程名 → /etc/pam.d/<同名> → 展开 substack  
3. 找到模块行：报错前缀（如 gkr-pam）对应模块 → `man pam_gnome_keyring`  
4. 分级判断：该行控制位是 required（阻断登录）还是 optional（仅副作用）——**报错≠登录失败**  
  
## 交叉  
  
- keyring 自启动项 → bootup-系统启动/07-用户会话阶段/XDG自启动；栈展开 → [README](README.md)  
