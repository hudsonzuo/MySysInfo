# 服务单元（构建规则）  
  
路径：OS基础信息/init系统/服务接口/服务单元  
来源：通用知识；实测样本 DIR:/usr/lib/systemd/system/  
验证：2026-10-25  
  
以 **service unit** 为主角的构建规则（target 语义 → [运行级别/](../../运行级别/)；启动原理 → [1号进程/启动服务/](../../1号进程/启动服务/)）  
  
## 文件结构（三段）  
  
| 段 | 关键指令 |  
|---|---|  
| [Unit] | Description/Documentation/Wants/Requires/After/Before/Condition* |  
| [Service] | **Type=**（simple/exec/forking/notify/dbus/idle）、ExecStart/ExecStop/ExecReload、Restart=、User/Group、Environment/EnvironmentFile、PrivateTmp 等加固指令 |  
| [Install] | WantedBy=/RequiredBy=/Alias=（enable 时生成符号链接的依据） |  
  
- Type 语义：notify=发 sd_notify 就绪信号（systemd 家族标准）；forking=传统守护（需 PIDFile）；simple=ExecStart 即就绪（乐观）  
  
## 文件系统规则  
  
- 文件名 = `<名字>.<类型>`；同名高优先级目录胜：**/etc/systemd/system/ > /run/ > /usr/lib/systemd/system/**（包安装）  
- 本机样本：sddm.service（/usr/lib，被 display-manager.service alias 引用，见 服务配置/）  
- 手册：man systemd.unit / systemd.service / systemd.exec（指令全集）  
  
## 编写判定  
  
- 一行常驻进程 → Type=simple；就绪需握手 → notify；第三方 fork 守护 → forking  
- 开机自启要 [Install] WantedBy=multi-user.target（或对应 target）+ systemctl enable  
