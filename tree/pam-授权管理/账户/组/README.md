# 组  
  
路径：pam-授权管理/账户/组  
定位：组成员身份 = 权限的载体（DAC 的 g 位、sudo 的 wheel、各类设备组的实际权力）  
来源：实测 TOOL:id, getent group；FILE:/etc/group（62 组）  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
```  
$ id aing  
uid=1000(aing) gid=1000(aing) 组=1000(aing),0(root),5(tty),6(disk),9(kmem),10(wheel),  
    20(dialout),27(video),250(portage),550(clock),78(kvm),245(locate),1001(kirus)  
```  
  
| 组 | 实际权力 | 风险 |  
|---|---|---|  
| **root(0)** | 可读写几乎所有文件（组同属主级） | 🔴 近乎等效 root，**应移除** |  
| **disk(6)** | 裸块设备 /dev/sd* 直读（可绕过文件系统权限） | 🔴 **应移除** |  
| **kmem(9)** | /dev/mem、/dev/kmem 直读写内核内存 | 🔴 **应移除** |  
| wheel(10) | sudo 提权资格（sudoers 配合） | 🟡 预期如此 |  
| video/tty/kvm/dialout/clock/locate/portage | 显示/终端/虚拟化/串口/时钟/mlocate/编译 | 🟢 桌面/开发常规 |  
  
## 通用知识  
  
- **成员来源两处**：/etc/group 第 4 字段（附加组）+ passwd 的 gid（主组）；`newgrp` 可临时切主组  
- **生效时机**：登录时 initgroups 一次性注入（PAM session 阶段）——改组成员**需重登录**才生效  
- 设备组的意义：logind 会话 ACL（→ bootup/06-login阶段/会话管理）之外的兜底访问权  
  
## 调查方法  
  
- `id <user>`（全量身份）；`getent group <g>`（反向查成员）  
- 整改：`gpasswd -d aing root/disk/kmem` 后重登录验证  
  
## 交叉  
  
- wheel↔sudo → 权限模型/sudo；设备组↔设备节点 → 权限模型/DAC  
