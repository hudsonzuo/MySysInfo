# 用户会话阶段  
  
路径：bootup-系统启动/07-用户会话阶段  
定位：登录成功 → 用户级 systemd + XDG 自启动把桌面会话拉满——启动时间线的收尾段  
来源：实测 TOOL:loginctl, systemctl --user, wpctl, kscreen-doctor；DIR:~/.config/autostart, /etc/xdg/autostart  
验证：2026-10-25  
  
## 历史实测（快照，勿作现状）
快照日期：2026-10-25
  
- 当前会话：aing@tty2（seat0，**Plasma X11**，sddm 拉起；Wayland 可选）  
- 用户级 systemd：enabled 仅 3 项（pipewire-pulse×2、wireplumber），Linger=no  
- XDG 自启动：/etc/xdg/autostart/ 23 项（系统级），~/.config/autostart/ 空  
- 会话子系统：音频 PipeWire 1.6.7 全活；蓝牙/打印 inactive（按需启）  
  
## 通用知识  
  
- **用户级 systemd**：systemd --user 实例随首次登录拉起（lingering 可免登录常驻）；unit 在 ~/.config/systemd/user/；环境经 environment.d 注入  
- **XDG 自启动规范**：*.desktop 置于 autostart 目录，OnlyShowIn/NotShowIn 过滤桌面；`X-GNOME-Autostart-enabled=false` 式禁用  
- **会话子系统**（登录后才激活的栈）：  
  - 音频：PipeWire（+wireplumber 会话管理，pulse 兼容层）  
  - 外设：USB 存储自动挂载（udisks2）、蓝牙（bluetoothd + 蓝牙管理器）、打印（CUPS）  
- Plasma 特有：Plasma 会话恢复、kactivitymanagerd、KDE 自启动扩展  
  
## 调查方法  
  
- `systemctl --user list-units` / `list-timers`；`systemctl --user graph`  
- 自启动审计：`ls ~/.config/autostart /etc/xdg/autostart`；KDE 系统设置→自启动  
- 音频：`wpctl status`；外设：`udevadm monitor`（热插拔，见 03-内核阶段/硬件驱起）  
  
## 子节点  
  
- [XDG自启动/](XDG自启动/) — autostart 规范、本机 23 项盘点、禁用审计  
- [用户级systemd/](用户级systemd/) — user unit、environment.d、lingering（Linger=no）  
- [显示设置/](显示设置/) — kscreen、模式/缩放（⚠ 输出名随 Wayland/X11 会话变化）  
- [音频栈/](音频栈/) — PipeWire 1.6.7 / WirePlumber、无声四查  
- [外设/](外设/) — USB 存储/蓝牙/打印/扫描/输入栈  
  
## 交叉  
  
- trash/用户应用配置.md、音频.md、外设.md 有效内容**已迁入上述子节点**  
- 上一阶段 → 06-login阶段；会话内运行态监控 → health-系统健康  
