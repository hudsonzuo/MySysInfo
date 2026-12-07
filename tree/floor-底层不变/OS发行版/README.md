# OS 发行版  
  
路径：底层不变/OS发行版  
来源：实测 FILE:/etc/os-release  
验证：2026-10-24  
  
## 定义  
  
重装 OS 意味一个系统的终止和新系统的开始，故发行版是底层不变信息。发行版决定包管理格式。  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-24
  
```  
NAME=Gentoo  ID=gentoo  
PRETTY_NAME="Gentoo Linux"  VERSION="2.18"  VERSION_ID="2.18"  
HOME_URL=https://www.gentoo.org/  
```  
  
- profile：`default/linux/amd64/23.0/desktop/plasma/systemd`（eselect profile show）  
- 由此推定包管理 = portage/ebuild（见 02-OS基础信息/包管理）  
  
## 工具  
  
TOOL: `cat /etc/os-release`；TOOL: `eselect profile show`  
